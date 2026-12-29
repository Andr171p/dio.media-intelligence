from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

import orjson
import pytest
from ddf.application.events import CollectedEvent
from ddf.application.outbox import OutboxMessage
from pydantic import BaseModel

from src.application.llm import LlmStructuredOutputError, LlmTask, LlmUnavailableError, bind_llm_client
from src.application.media import (
    AssetStatus,
    FileMeta,
    MediaAsset,
    MediaDownloadGrant,
    MediaProcessingJob,
    ProcessingOperation,
    bind_media_client,
)
from src.application.preparation import MediaCapabilities, orchestration, plan_source_job
from src.application.progress import bind_progress_tracker
from src.application.subtitles.builders import render_subtitles_srt, render_subtitles_webvtt
from src.application.subtitles.segmenter import MAX_CHARS_PER_LINE, MAX_LINES_PER_CUE, segment_speech_items_to_cues
from src.application.timeline.builders import render_chapters_webvtt
from src.application.timeline.chapters import build_chapters_for_timeline
from src.application.timeline.dtos import DraftChapterLLMItem, GeneratedChaptersLLMOutput
from src.application.timeline.importers import (
    stream_transcript_into_timeline,
    stream_visual_ndjson_into_timeline,
)
from src.domain.participants import (
    ConfidenceLevel,
    Participant,
    ParticipantPresence,
    SpeakerCluster,
    SpeakerRevision,
)
from src.domain.recordings import (
    EffortTier,
    PreparationStage,
    PreparationStatus,
    Recording,
    RecordingPreparation,
    RecordingStatus,
    SourceOrigin,
)
from src.domain.recordings import logic as recording_logic
from src.domain.subtitles import SubtitleCue, SubtitleTrack
from src.domain.timeline import (
    TimelineChapter,
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)
from src.infra.progress.in_memory import InMemoryProgressTracker


@dataclass
class FakeUoW:
    commits: int = 0

    async def __aenter__(self) -> FakeUoW:
        return self

    async def __aexit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        return None

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        return None

    async def flush(self) -> None:
        return None


@dataclass
class FakeEventStore:
    recorded: list[CollectedEvent] = field(default_factory=list)

    async def record_all(self, events: Sequence[CollectedEvent]) -> None:
        self.recorded.extend(events)


@dataclass
class FakeOutbox:
    messages: list[OutboxMessage] = field(default_factory=list)

    async def save_all(self, messages: Sequence[OutboxMessage]) -> None:
        self.messages.extend(messages)

    async def acquire(self, limit: int = 100) -> list[OutboxMessage]:
        _ = limit
        return list(self.messages)


@dataclass
class FakeRecordingRepo:
    items: dict[UUID, Recording] = field(default_factory=dict)

    async def read(self, uid: UUID) -> Recording | None:
        return self.items.get(uid)

    async def read_for_update(self, uid: UUID, *, skip_locked: bool = False) -> Recording | None:
        _ = skip_locked
        return self.items.get(uid)

    async def update(self, entity: Recording) -> None:
        self.items[entity.id] = entity


@dataclass
class FakePreparationRepo:
    items: dict[UUID, RecordingPreparation] = field(default_factory=dict)

    async def read(self, uid: UUID) -> RecordingPreparation | None:
        return self.items.get(uid)

    async def read_for_update(self, uid: UUID, *, skip_locked: bool = False) -> RecordingPreparation | None:
        _ = skip_locked
        return self.items.get(uid)

    async def update(self, entity: RecordingPreparation) -> None:
        self.items[entity.id] = entity


@dataclass
class FakeTimelineRepo:
    revisions: dict[UUID, TimelineRevision] = field(default_factory=dict)
    sources: dict[UUID, list[TimelineRevisionSource]] = field(default_factory=dict)
    items: dict[UUID, list[TimelineItem]] = field(default_factory=dict)
    chapters: dict[UUID, list[TimelineChapter]] = field(default_factory=dict)

    async def create(self, entity: TimelineRevision) -> TimelineRevision:
        self.revisions[entity.id] = entity
        return entity

    async def read(self, uid: UUID) -> TimelineRevision | None:
        return self.revisions.get(uid)

    async def read_for_update(self, uid: UUID, *, skip_locked: bool = False) -> TimelineRevision | None:
        _ = skip_locked
        return self.revisions.get(uid)

    async def update(self, entity: TimelineRevision) -> None:
        self.revisions[entity.id] = entity

    async def clear_revision_contents(self, timeline_revision_id: UUID) -> None:
        self.sources.pop(timeline_revision_id, None)
        self.items.pop(timeline_revision_id, None)
        self.chapters.pop(timeline_revision_id, None)

    async def add_sources(self, sources: Sequence[TimelineRevisionSource]) -> None:
        for src in sources:
            self.sources.setdefault(src.timeline_revision_id, []).append(src)

    async def add_items(self, items: Sequence[TimelineItem]) -> None:
        for item in items:
            self.items.setdefault(item.timeline_revision_id, []).append(item)

    async def list_items(
        self,
        timeline_revision_id: UUID,
        *,
        kind: TimelineItemKind | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
    ) -> tuple[TimelineItem, ...]:
        _ = (from_ms, to_ms)
        stored = self.items.get(timeline_revision_id, [])
        filtered = [i for i in stored if kind is None or i.kind is kind]
        filtered.sort(key=lambda i: (i.start_ms, i.id))
        return tuple(filtered)

    async def replace_chapters(
        self,
        timeline_revision_id: UUID,
        chapters: Sequence[TimelineChapter],
    ) -> None:
        self.chapters[timeline_revision_id] = list(chapters)

    async def list_chapters(self, timeline_revision_id: UUID) -> tuple[TimelineChapter, ...]:
        return tuple(self.chapters.get(timeline_revision_id, ()))


@dataclass
class FakeSubtitleRepo:
    tracks: dict[UUID, SubtitleTrack] = field(default_factory=dict)
    cues: dict[UUID, tuple[SubtitleCue, ...]] = field(default_factory=dict)

    async def create(self, entity: SubtitleTrack) -> SubtitleTrack:
        self.tracks[entity.id] = entity
        return entity

    async def replace_cues(self, track_id: UUID, cues: Sequence[SubtitleCue]) -> None:
        self.cues[track_id] = tuple(cues)

    async def list_by_timeline_revision(self, timeline_revision_id: UUID) -> tuple[SubtitleTrack, ...]:
        return tuple(t for t in self.tracks.values() if t.timeline_revision_id == timeline_revision_id)


@dataclass
class FakeMediaClient:
    jobs: dict[UUID, MediaProcessingJob] = field(default_factory=dict)
    blobs: dict[str, bytes] = field(default_factory=dict)
    created_calls: list[tuple[UUID, str, dict[str, object]]] = field(default_factory=list)

    async def get_asset(self, asset_id: UUID) -> MediaAsset:
        return MediaAsset(
            id=asset_id,
            status=AssetStatus.READY,
            meta=FileMeta(filename="meeting.mp4", size_bytes=1024, content_type="video/mp4"),
            created_at=datetime.now(UTC),
        )

    async def create_processing_job(
        self,
        asset_id: UUID,
        *,
        operation: ProcessingOperation,
        params: dict[str, object] | None = None,
    ) -> MediaProcessingJob:
        self.created_calls.append((asset_id, operation, dict(params or {})))
        existing = next((j for j in self.jobs.values() if j.asset_id == asset_id), None)
        if existing is not None:
            return existing
        job = MediaProcessingJob(id=uuid4(), asset_id=asset_id, operation=operation, status="pending")
        self.jobs[job.id] = job
        return job

    async def get_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob:
        _ = asset_id
        return self.jobs[job_id]

    async def cancel_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob:
        _ = asset_id
        return self.jobs[job_id]

    async def resolve_download(self, asset_id: UUID) -> MediaDownloadGrant:
        return MediaDownloadGrant(
            url=f"http://localhost:8090/media/{asset_id}",  # type: ignore[arg-type]
            expires_at=datetime.now(UTC),
        )

    async def stream_asset(self, grant: MediaDownloadGrant) -> AsyncIterator[bytes]:
        asset_key = str(grant.url).rsplit("/", maxsplit=1)[-1]
        payload = self.blobs[asset_key]
        # Намеренно отдаём маленькими кусками по 19 байт, проверяя потоковый ijson и NDJSON буфер
        for idx in range(0, len(payload), 19):
            yield payload[idx : idx + 19]


@dataclass
class FakeLlmClient:
    configured: bool = True
    error: Exception | None = None
    output: BaseModel | None = None

    @property
    def is_configured(self) -> bool:
        return self.configured

    def model_for_task(self, task: LlmTask) -> str:
        return f"fake-{task}"

    async def generate_structured[SchemaT: BaseModel](
        self,
        *,
        task: LlmTask,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        temperature: float = 0.1,
        max_output_tokens: int | None = None,
    ) -> SchemaT:
        _ = (task, system_prompt, user_prompt, response_schema, temperature, max_output_tokens)
        if self.error is not None:
            raise self.error
        assert self.output is not None
        return self.output  # type: ignore[return-value]


def test_planner_always_enables_word_timestamps_and_single_job_per_source() -> None:
    now = datetime.now(UTC)
    recording = recording_logic.create_recording(
        organization_id=uuid4(),
        created_by=uuid4(),
        title="Архитектурный синк",
        effort=EffortTier.FAST,
        now=now,
    )
    video_src = recording.attach_source(
        asset_id=uuid4(),
        origin=SourceOrigin.UPLOAD,
        meta={"contentType": "video/mp4", "filename": "call.mp4"},
        now=now,
    )
    audio_src = recording.attach_source(
        asset_id=uuid4(),
        origin=SourceOrigin.UPLOAD,
        meta={"contentType": "audio/ogg", "filename": "voice.ogg"},
        now=now,
    )

    video_op, video_params = plan_source_job(
        video_src,
        effort=EffortTier.FAST,
        language="ru-RU",
        floor=MediaCapabilities(
            diarization=True,
            video_mode="balanced",
            max_visual_frames=200,
            ocr_mode="accuracy",
            vision_mode="balanced",
        ),
    )
    assert video_op == "video_analysis"
    assert video_params["content_type"] == "screen_share"
    assert video_params["failure_policy"] == "best_effort"
    assert video_params["mode"] == "balanced"
    assert video_params["max_visual_frames"] == 200
    transcription = video_params["transcription"]
    assert isinstance(transcription, dict)
    assert transcription["word_timestamps"] is True
    assert transcription["diarization"] is True
    assert transcription["profile"] == "fast"

    audio_op, audio_params = plan_source_job(audio_src, effort=EffortTier.FAST)
    assert audio_op == "transcribe"
    assert audio_params["word_timestamps"] is True
    assert audio_params["diarization"] is False


@pytest.mark.asyncio
async def test_streaming_importers_and_subtitles_and_dynamic_speakers() -> None:
    now = datetime.now(UTC)
    recording = recording_logic.create_recording(
        organization_id=uuid4(),
        created_by=uuid4(),
        title="Демо продукта",
        now=now,
    )
    first_src = recording.attach_source(
        asset_id=uuid4(),
        origin=SourceOrigin.UPLOAD,
        duration_ms=10_000,
        meta={"contentType": "video/mp4"},
        now=now,
    )
    second_src = recording.attach_source(
        asset_id=uuid4(),
        origin=SourceOrigin.UPLOAD,
        duration_ms=30_000,
        meta={"contentType": "video/mp4"},
        now=now,
    )
    assert first_src.offset_ms == 0
    assert second_src.offset_ms == 10_000

    transcript_bytes = orjson.dumps(
        {
            "language": "ru",
            "duration_ms": 30_000,
            "speaker_scope": "chunk",
            "speaker_overlaps": [
                {
                    "left_chunk_index": 0,
                    "right_chunk_index": 1,
                    "zone_start_ms": 5_000,
                    "zone_end_ms": 7_000,
                    "left_speaker": "c0:SPK_0",
                    "right_speaker": "c1:SPK_1",
                    "overlap_ms": 1_800,
                    "left_zone_ms": 1_900,
                    "right_zone_ms": 1_850,
                    "matched_words": 6,
                },
            ],
            "segments": [
                {
                    "id": "seg-1",
                    "speaker": "SPK_0",
                    "text": (
                        "Всем привет, сегодня разбираем новую архитектуру нашего сервиса "
                        "и проверяем нарезку длинных субтитров."
                    ),
                    "started_ms": 500,
                    "ended_ms": 5_200,
                    "words": [
                        {"text": "Всем", "started_ms": 500, "ended_ms": 800},
                        {"text": "привет,", "started_ms": 820, "ended_ms": 1_200},
                        {"text": "сегодня", "started_ms": 1_800, "ended_ms": 2_200},
                        {"text": "разбираем", "started_ms": 2_220, "ended_ms": 2_700},
                        {"text": "новую", "started_ms": 2_720, "ended_ms": 3_000},
                        {"text": "архитектуру", "started_ms": 3_020, "ended_ms": 3_600},
                        {"text": "нашего", "started_ms": 3_620, "ended_ms": 3_950},
                        {"text": "сервиса", "started_ms": 3_970, "ended_ms": 4_350},
                        {"text": "и", "started_ms": 4_370, "ended_ms": 4_450},
                        {"text": "проверяем", "started_ms": 4_470, "ended_ms": 4_850},
                        {"text": "нарезку", "started_ms": 4_860, "ended_ms": 5_050},
                        {"text": "субтитров.", "started_ms": 5_060, "ended_ms": 5_200},
                    ],
                },
            ],
        },
    )
    ndjson_bytes = (
        orjson.dumps(
            {
                "frame_index": 0,
                "timestamp_ms": 1_000,
                "reason": "scene_change",
                "ocr": {"text": "Слайд 1: Timeline", "width": 1920, "height": 1080, "lines": []},
                "vision": {
                    "kind": "slide",
                    "description": "Схема нормализованного таймлайна",
                    "observations": ["Показаны блоки Audio и Video"],
                    "limitations": [],
                },
            },
        )
        + b"\n"
    )

    async def _chunked(data: bytes) -> AsyncIterator[bytes]:
        for i in range(0, len(data), 13):
            yield data[i : i + 13]

    rev_id = uuid4()
    collected_items: list[TimelineItem] = []

    async def _collect(batch: list[TimelineItem]) -> None:
        collected_items.extend(batch)

    summary = await stream_transcript_into_timeline(
        _chunked(transcript_bytes),
        timeline_revision_id=rev_id,
        recording_id=recording.id,
        source=second_src,
        flush_batch=_collect,
        now=now,
        batch_size=1,
    )
    visual_count = await stream_visual_ndjson_into_timeline(
        _chunked(ndjson_bytes),
        timeline_revision_id=rev_id,
        recording_id=recording.id,
        source=second_src,
        flush_batch=_collect,
        now=now,
    )

    assert summary.items_count == 1
    assert visual_count == 1
    assert summary.speaker_overlaps[0]["left_speaker"] == "s1:c0:SPK_0"
    assert summary.speaker_overlaps[0]["zone_start_ms"] == 15_000

    speech_item = next(i for i in collected_items if i.kind is TimelineItemKind.SPEECH)
    assert speech_item.start_ms == 10_500
    assert speech_item.speaker_key == "s1:SPK_0"

    track_id = uuid4()
    cues = segment_speech_items_to_cues(track_id, (speech_item,), now=now)
    assert len(cues) >= 2
    for cue in cues:
        lines = cue.text.splitlines()
        assert len(lines) <= MAX_LINES_PER_CUE
        assert all(len(line) <= MAX_CHARS_PER_LINE for line in lines)

    # Динамическая подстановка реального имени участника из SpeakerRevision и локальный сдвиг -offset_ms
    speaker_rev_id = uuid4()
    participant = Participant(
        recording_id=recording.id,
        speaker_revision_id=speaker_rev_id,
        presence=ParticipantPresence.ATTENDEE,
        display_name="Андрей Косов",
        confidence=ConfidenceLevel.HIGH,
        created_at=now,
        updated_at=now,
    )
    cluster = SpeakerCluster(
        recording_id=recording.id,
        speaker_revision_id=speaker_rev_id,
        timeline_revision_id=rev_id,
        cluster_key="G0",
        display_label="Спикер 1",
        raw_speaker_keys=("s1:SPK_0",),
        participant_id=participant.id,
        binding_confidence=ConfidenceLevel.HIGH,
        accepted=True,
        created_at=now,
        updated_at=now,
    )
    speaker_revision = SpeakerRevision(
        id=speaker_rev_id,
        recording_id=recording.id,
        organization_id=recording.organization_id,
        timeline_revision_id=rev_id,
        number=1,
        participants=[participant],
        clusters=[cluster],
        created_at=now,
        updated_at=now,
    )

    vtt = render_subtitles_webvtt(
        cues,
        speaker_revision=speaker_revision,
        include_speakers=True,
        offset_ms=second_src.offset_ms,
    )
    srt = render_subtitles_srt(
        cues,
        speaker_revision=speaker_revision,
        include_speakers=True,
        offset_ms=second_src.offset_ms,
    )
    assert vtt.startswith("WEBVTT\n\n1\n00:00:00.500 --> ")
    assert "<v Андрей Косов>" in vtt
    assert "[Андрей Косов]" in srt


@pytest.mark.asyncio
async def test_full_orchestration_pipeline_and_graceful_partial_degradation() -> None:
    now = datetime.now(UTC)
    recording = recording_logic.create_recording(
        organization_id=uuid4(),
        created_by=uuid4(),
        title="Планирование Q3",
        context="Термины: DIOS, Media Intelligence",
        effort=EffortTier.BALANCED,
        now=now,
    )
    asset_id = uuid4()
    source = recording.attach_source(
        asset_id=asset_id,
        origin=SourceOrigin.UPLOAD,
        meta={"contentType": "video/mp4", "filename": "planning.mp4"},
        now=now,
    )
    preparation = RecordingPreparation(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        effort=EffortTier.BALANCED,
        created_at=now,
        updated_at=now,
    )
    recording.start_preparation(preparation_id=preparation.id, effort=EffortTier.BALANCED, now=now)

    transcript_asset_id = uuid4()
    timeline_asset_id = uuid4()
    job_id = uuid4()

    fake_media = FakeMediaClient(
        jobs={
            job_id: MediaProcessingJob(
                id=job_id,
                asset_id=asset_id,
                operation="video_analysis",
                status="succeeded",
                result={
                    "durationMs": 180_000,
                    "language": "ru",
                    "partial": True,
                    "failedInferencesCount": 1,
                    "transcriptAssetId": str(transcript_asset_id),
                    "timelineAssetId": str(timeline_asset_id),
                },
                artifacts=(
                    MediaProcessingJob.MediaAssetRef(id=transcript_asset_id, type="transcript"),
                    MediaProcessingJob.MediaAssetRef(id=timeline_asset_id, type="timeline"),
                ),
            ),
        },
        blobs={
            str(transcript_asset_id): orjson.dumps(
                {
                    "language": "ru",
                    "duration_ms": 180_000,
                    "segments": [
                        {
                            "id": "1",
                            "speaker": "S0",
                            "text": "Вступление и цели квартала.",
                            "started_ms": 0,
                            "ended_ms": 20_000,
                        },
                        {
                            "id": "2",
                            "speaker": "S1",
                            "text": "Разбор архитектуры DIOS Media.",
                            "started_ms": 45_000,
                            "ended_ms": 95_000,
                        },
                        {
                            "id": "3",
                            "speaker": "S0",
                            "text": "План релиза и итоги встречи.",
                            "started_ms": 120_000,
                            "ended_ms": 175_000,
                        },
                    ],
                },
            ),
            str(timeline_asset_id): orjson.dumps(
                {
                    "frame_index": 5,
                    "timestamp_ms": 46_000,
                    "reason": "scene_change",
                    "vision": {
                        "kind": "diagram",
                        "description": "Диаграмма компонентов DIOS",
                        "observations": [],
                        "limitations": [],
                    },
                },
            )
            + b"\n",
        },
    )

    fake_llm = FakeLlmClient(
        output=GeneratedChaptersLLMOutput(
            chapters=[
                DraftChapterLLMItem(start_ms=0, title="Цели квартала", summary="Обзор задач"),
                DraftChapterLLMItem(
                    start_ms=45_000,
                    title="Архитектура DIOS Media",
                    summary="Обсуждение схемы",
                    preview_anchor_index=0,
                ),
                DraftChapterLLMItem(start_ms=120_000, title="План релиза", summary="Фиксация сроков"),
            ],
        ),
    )
    tracker = InMemoryProgressTracker()
    bind_media_client(fake_media)
    bind_llm_client(fake_llm)
    bind_progress_tracker(tracker)

    rec_repo = FakeRecordingRepo(items={recording.id: recording})
    prep_repo = FakePreparationRepo(items={preparation.id: preparation})
    tl_repo = FakeTimelineRepo()
    sub_repo = FakeSubtitleRepo()
    ev_store = FakeEventStore()
    outbox = FakeOutbox()
    uow = FakeUoW()

    dispatched = await orchestration.start_media_jobs(
        recording.id,
        preparation.id,
        recording_repository=rec_repo,
        preparation_repository=prep_repo,
        uow=uow,
    )
    assert len(dispatched) == 1
    assert dispatched[0].is_terminal is True

    imported = await orchestration.import_timeline(
        recording.id,
        preparation.id,
        recording_repository=rec_repo,
        preparation_repository=prep_repo,
        timeline_repository=tl_repo,
        uow=uow,
    )
    assert imported.timeline_revision_id is not None
    assert imported.duration_ms == 180_000
    assert source.duration_ms == 180_000
    assert recording.language == "ru"

    track_id = await orchestration.build_subtitles(
        recording.id,
        preparation.id,
        imported.timeline_revision_id,
        recording_repository=rec_repo,
        preparation_repository=prep_repo,
        timeline_repository=tl_repo,
        subtitle_repository=sub_repo,
        event_store=ev_store,
        outbox=outbox,
        uow=uow,
    )
    assert len(sub_repo.cues[track_id]) >= 3

    chapters_count = await orchestration.build_chapters(
        recording.id,
        preparation.id,
        imported.timeline_revision_id,
        duration_ms=imported.duration_ms,
        recording_repository=rec_repo,
        preparation_repository=prep_repo,
        timeline_repository=tl_repo,
        event_store=ev_store,
        outbox=outbox,
        uow=uow,
    )
    assert chapters_count == 3
    chapters = await tl_repo.list_chapters(imported.timeline_revision_id)
    assert [c.start_ms for c in chapters] == [0, 45_000, 120_000]
    assert [c.end_ms for c in chapters] == [45_000, 120_000, 180_000]
    assert chapters[1].preview_item_id is not None
    assert "WEBVTT" in render_chapters_webvtt(chapters)

    await orchestration.complete_preparation(
        recording.id,
        preparation.id,
        recording_repository=rec_repo,
        preparation_repository=prep_repo,
        timeline_repository=tl_repo,
        event_store=ev_store,
        outbox=outbox,
        uow=uow,
    )

    # Так как video_analysis вернул partial=True, запись переходит в PARTIAL (usable!), а не падает
    assert recording.status is RecordingStatus.PARTIAL
    assert recording.status.is_usable is True
    assert recording.current_timeline_revision_id == imported.timeline_revision_id
    assert recording.limitations is not None and "media" in recording.limitations
    assert preparation.status is PreparationStatus.SUCCEEDED
    assert preparation.stage is PreparationStage.COMPLETED
    assert tl_repo.revisions[imported.timeline_revision_id].status is TimelineRevisionStatus.READY

    final_progress = await tracker.get("recording", recording.id)
    assert final_progress is not None
    assert final_progress.percent == 100


@pytest.mark.asyncio
async def test_chapters_graceful_degradation_on_llm_error() -> None:
    now = datetime.now(UTC)
    recording = recording_logic.create_recording(
        organization_id=uuid4(),
        created_by=uuid4(),
        title="Архитектурный обзор",
        now=now,
    )
    rev_id = uuid4()
    source_id = uuid4()
    items = tuple(
        TimelineItem(
            timeline_revision_id=rev_id,
            recording_id=recording.id,
            source_id=source_id,
            kind=TimelineItemKind.SPEECH,
            start_ms=idx * 40_000,
            end_ms=idx * 40_000 + 20_000,
            import_key=f"s0:speech:{idx}",
            text=f"Тема блока {idx}",
            created_at=now,
            updated_at=now,
        )
        for idx in range(4)
    )

    bind_llm_client(FakeLlmClient(error=LlmUnavailableError("gateway timeout")))
    fallback_chapters, limitation = await build_chapters_for_timeline(
        recording,
        timeline_revision_id=rev_id,
        items=items,
        duration_ms=180_000,
        now=now,
    )
    assert len(fallback_chapters) == 1
    assert fallback_chapters[0].start_ms == 0
    assert fallback_chapters[0].end_ms == 180_000
    assert limitation is not None and limitation["reason"] == "llm_unavailable"
    _ = LlmStructuredOutputError
