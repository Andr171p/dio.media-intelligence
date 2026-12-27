"""Сборка ревизии Timeline: создание, потоковый импорт артефактов и публикация."""

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from ddf.application.exceptions import NotFoundError
from ddf.application.outbox import OutboxStore, save_events_to_outbox
from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found

from src.application.media import MediaAssetRepository, MediaProcessingJob, MediaProcessingRepository
from src.application.preparation.planner import source_jobs_by_id
from src.application.recordings.repositories import RecordingRepository
from src.domain.recordings import Recording, RecordingSource, RecordingStatus
from src.domain.timeline import (
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)

from .exceptions import TimelineImportError
from .repositories import TimelineRevisionRepository
from .streaming import iter_jsonl_objects, iter_transcript_segments

_IMPORT_BATCH_SIZE = 300


def _now() -> datetime:
    return datetime.now(UTC)


def _preparation(recording: Recording) -> dict[str, object]:
    return dict(recording.preparation or {})


def _require_source(recording: Recording, source_id: UUID) -> RecordingSource:
    source = next((item for item in recording.sources if item.id == source_id), None)
    if source is None:
        raise NotFoundError(f"Recording source {source_id!r} was not found.")
    return source


def _job_id(job: dict[str, object] | None) -> UUID | None:
    if job is None or job.get("jobId") is None:
        return None
    return UUID(str(job["jobId"]))


def _artifact_id(job: MediaProcessingJob, artifact_type: str) -> UUID | None:
    for artifact in job.artifacts:
        if artifact.type == artifact_type:
            return artifact.id

    result = job.result or {}
    fallback_key = "transcriptAssetId" if artifact_type == "transcript" else "timelineAssetId"
    snake_key = "transcript_asset_id" if artifact_type == "transcript" else "timeline_asset_id"
    raw = result.get(snake_key, result.get(fallback_key))
    if raw is None:
        return None
    return UUID(str(raw))


def _as_int(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _speech_payload(segment: Mapping[str, object]) -> dict[str, object]:
    payload: dict[str, object] = {}
    confidence = segment.get("confidence")
    if isinstance(confidence, int | float):
        payload["confidence"] = confidence
    return payload


def _visual_text(observation: Mapping[str, object]) -> str | None:
    vision = observation.get("vision")
    if isinstance(vision, dict):
        description = vision.get("description")
        if isinstance(description, str) and description.strip():
            return description

    ocr = observation.get("ocr")
    if isinstance(ocr, dict):
        text = ocr.get("text")
        if isinstance(text, str) and text.strip():
            return text
    return None


def _visual_payload(observation: Mapping[str, object]) -> dict[str, object]:
    payload: dict[str, object] = {
        "frame_index": observation.get("frame_index"),
        "reason": observation.get("reason"),
        "frame_asset_id": observation.get("frame_asset_id"),
    }
    ocr = observation.get("ocr")
    if isinstance(ocr, dict) and isinstance(ocr.get("text"), str):
        payload["ocr_text"] = ocr["text"]
    vision = observation.get("vision")
    if isinstance(vision, dict) and vision.get("kind") is not None:
        payload["vision_kind"] = vision.get("kind")
    return payload


async def _flush_items(
    revision_id: UUID,
    batch: list[TimelineItem],
    *,
    timeline_revision_repository: TimelineRevisionRepository,
) -> None:
    if not batch:
        return
    await timeline_revision_repository.add_items(revision_id, batch)
    batch.clear()


async def begin_timeline_import(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    uow: UnitOfWork,
) -> UUID:
    """Создаёт building-ревизию Timeline или возвращает уже начатую для этой подготовки."""

    recording = await get_or_raise_not_found(recording_repository.read_for_update, recording_id, Recording)
    if recording.status is not RecordingStatus.PROCESSING:
        raise TimelineImportError(recording_id, reason=f"recording status is {recording.status.value!r}")

    if any(source.duration_ms is None for source in recording.sources):
        raise TimelineImportError(recording_id, reason="source duration is missing")

    preparation = _preparation(recording)
    existing_id = preparation.get("timelineRevisionId")
    if existing_id is not None:
        revision = await timeline_revision_repository.read(UUID(str(existing_id)))
        if revision is None:
            raise TimelineImportError(recording_id, reason="stored timeline revision was not found")
        if revision.status in {TimelineRevisionStatus.BUILDING, TimelineRevisionStatus.READY}:
            await uow.commit()
            return revision.id
        raise TimelineImportError(recording_id, reason=f"timeline revision status is {revision.status.value!r}")

    now = _now()
    revision = TimelineRevision(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        previous_revision_id=recording.current_timeline_revision_id,
        created_at=now,
        updated_at=now,
    )
    await timeline_revision_repository.create(revision)

    jobs = source_jobs_by_id(recording.preparation)
    sources = [
        TimelineRevisionSource(
            timeline_revision_id=revision.id,
            source_id=source.id,
            position=source.position,
            offset_ms=source.offset_ms,
            duration_ms=source.duration_ms,
            processing_job_id=_job_id(jobs.get(str(source.id))),
            created_at=now,
            updated_at=now,
        )
        for source in recording.sources
    ]
    await timeline_revision_repository.add_revision_sources(revision.id, sources)

    recording.mark_preparation_stage(
        stage="importing_timeline",
        now=now,
        extra={"timelineRevisionId": str(revision.id)},
    )
    await recording_repository.update(recording)
    await uow.commit()
    return revision.id


async def _import_transcript(
    *,
    recording_id: UUID,
    revision_id: UUID,
    source: RecordingSource,
    transcript_asset_id: UUID,
    media_asset_repository: MediaAssetRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    now: datetime,
) -> tuple[bool, bool]:
    missing_timestamps = False
    imported = False
    batch: list[TimelineItem] = []
    index = 0
    async for segment in iter_transcript_segments(media_asset_repository.iter_download(transcript_asset_id)):
        item, gap = _speech_or_gap_item(
            recording_id=recording_id,
            revision_id=revision_id,
            source=source,
            segment=segment,
            index=index,
            now=now,
        )
        missing_timestamps = missing_timestamps or gap
        imported = True
        batch.append(item)
        if len(batch) >= _IMPORT_BATCH_SIZE:
            await _flush_items(revision_id, batch, timeline_revision_repository=timeline_revision_repository)
        index += 1
    await _flush_items(revision_id, batch, timeline_revision_repository=timeline_revision_repository)
    return imported, missing_timestamps


async def _import_visuals(
    *,
    recording_id: UUID,
    revision_id: UUID,
    source: RecordingSource,
    timeline_asset_id: UUID,
    media_asset_repository: MediaAssetRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    now: datetime,
) -> bool:
    imported = False
    batch: list[TimelineItem] = []
    index = 0
    async for observation in iter_jsonl_objects(media_asset_repository.iter_download(timeline_asset_id)):
        batch.append(
            _visual_item(
                recording_id=recording_id,
                revision_id=revision_id,
                source=source,
                observation=observation,
                index=index,
                now=now,
            ),
        )
        imported = True
        if len(batch) >= _IMPORT_BATCH_SIZE:
            await _flush_items(revision_id, batch, timeline_revision_repository=timeline_revision_repository)
        index += 1
    await _flush_items(revision_id, batch, timeline_revision_repository=timeline_revision_repository)
    return imported


def _import_limitations(
    preparation: dict[str, object],
    *,
    missing_timestamps: bool,
    missing_transcript: bool,
) -> dict[str, object]:
    stored_limitations = preparation.get("limitations")
    limitations = dict(stored_limitations) if isinstance(stored_limitations, dict) else {"reasons": [], "sources": []}
    raw_reasons = limitations.get("reasons")
    reasons = [str(item) for item in raw_reasons] if isinstance(raw_reasons, list) else []
    if missing_timestamps and "missing_speech_timestamps" not in reasons:
        reasons.append("missing_speech_timestamps")
    if missing_transcript and "missing_transcript" not in reasons:
        reasons.append("missing_transcript")
    return {**limitations, "reasons": reasons}


async def import_source_artifacts(
    recording_id: UUID,
    source_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    media_processing_repository: MediaProcessingRepository,
    media_asset_repository: MediaAssetRepository,
    uow: UnitOfWork,
) -> None:
    """Импортирует transcript и timeline.jsonl одного источника пакетами."""

    recording = await get_or_raise_not_found(recording_repository.read, recording_id, Recording)
    source = _require_source(recording, source_id)
    preparation = _preparation(recording)
    revision_id_raw = preparation.get("timelineRevisionId")
    if revision_id_raw is None:
        raise TimelineImportError(recording_id, reason="timeline revision is missing")

    revision_id = UUID(str(revision_id_raw))
    revision = await get_or_raise_not_found(timeline_revision_repository.read, revision_id, TimelineRevision)
    if revision.status is TimelineRevisionStatus.READY:
        return
    if revision.status is not TimelineRevisionStatus.BUILDING:
        raise TimelineImportError(recording_id, reason=f"timeline revision status is {revision.status.value!r}")

    stored_job = source_jobs_by_id(recording.preparation).get(str(source_id))
    if stored_job is None or stored_job.get("jobId") is None:
        raise TimelineImportError(recording_id, reason=f"processing job for source {source_id} is missing")

    job = await media_processing_repository.get_processing_job(source.asset_id, UUID(str(stored_job["jobId"])))
    transcript_asset_id = _artifact_id(job, "transcript")
    timeline_asset_id = _artifact_id(job, "timeline")

    now = _now()
    imported_speech = False
    missing_timestamps = False
    if transcript_asset_id is not None:
        imported_speech, missing_timestamps = await _import_transcript(
            recording_id=recording.id,
            revision_id=revision_id,
            source=source,
            transcript_asset_id=transcript_asset_id,
            media_asset_repository=media_asset_repository,
            timeline_revision_repository=timeline_revision_repository,
            now=now,
        )
    elif job.operation == "transcribe":
        raise TimelineImportError(recording_id, reason=f"transcript artifact is missing for source {source_id}")

    imported_visual = False
    if timeline_asset_id is not None:
        imported_visual = await _import_visuals(
            recording_id=recording.id,
            revision_id=revision_id,
            source=source,
            timeline_asset_id=timeline_asset_id,
            media_asset_repository=media_asset_repository,
            timeline_revision_repository=timeline_revision_repository,
            now=now,
        )

    if not imported_speech and not imported_visual:
        raise TimelineImportError(recording_id, reason=f"source {source_id} has no importable artifacts")

    missing_transcript = job.operation == "video_analysis" and transcript_asset_id is None
    if missing_timestamps or missing_transcript:
        recording = await get_or_raise_not_found(recording_repository.read_for_update, recording_id, Recording)
        recording.mark_preparation_stage(
            stage="importing_timeline",
            now=_now(),
            extra={
                "limitations": _import_limitations(
                    _preparation(recording),
                    missing_timestamps=missing_timestamps,
                    missing_transcript=missing_transcript,
                ),
            },
        )
        await recording_repository.update(recording)

    await uow.commit()


async def publish_timeline_revision(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> UUID:
    """Публикует собранную ревизию Timeline. Текущая ссылка записи обновится при complete."""

    recording = await get_or_raise_not_found(recording_repository.read, recording_id, Recording)
    revision_id_raw = _preparation(recording).get("timelineRevisionId")
    if revision_id_raw is None:
        raise TimelineImportError(recording_id, reason="timeline revision is missing")

    revision = await get_or_raise_not_found(
        timeline_revision_repository.read_for_update,
        UUID(str(revision_id_raw)),
        TimelineRevision,
    )
    if revision.status is TimelineRevisionStatus.READY:
        await uow.commit()
        return revision.id
    if revision.status is not TimelineRevisionStatus.BUILDING:
        raise TimelineImportError(recording_id, reason=f"timeline revision status is {revision.status.value!r}")

    revision.publish(now=_now())
    await timeline_revision_repository.update(revision)
    await save_events_to_outbox(outbox, revision)
    await uow.commit()
    return revision.id


def _speech_or_gap_item(
    *,
    recording_id: UUID,
    revision_id: UUID,
    source: RecordingSource,
    segment: Mapping[str, object],
    index: int,
    now: datetime,
) -> tuple[TimelineItem, bool]:
    started = _as_int(segment.get("started_ms", segment.get("startedMs")))
    ended = _as_int(segment.get("ended_ms", segment.get("endedMs")))
    text = segment.get("text")
    speaker = segment.get("speaker")
    speaker_key = speaker if isinstance(speaker, str) and speaker else None
    speech_text = text if isinstance(text, str) else None

    if started is None or ended is None:
        return (
            TimelineItem(
                timeline_revision_id=revision_id,
                recording_id=recording_id,
                source_id=source.id,
                kind=TimelineItemKind.GAP,
                start_ms=source.offset_ms,
                end_ms=None if source.duration_ms is None else source.offset_ms + source.duration_ms,
                speaker_key=speaker_key,
                text=speech_text,
                payload={"reason": "missing_speech_timestamps"},
                import_key=f"{source.id}:transcript:gap:{index}",
                created_at=now,
                updated_at=now,
            ),
            True,
        )

    start_ms = started + source.offset_ms
    end_ms = ended + source.offset_ms
    end_ms = max(end_ms, start_ms)

    return (
        TimelineItem(
            timeline_revision_id=revision_id,
            recording_id=recording_id,
            source_id=source.id,
            kind=TimelineItemKind.SPEECH,
            start_ms=start_ms,
            end_ms=end_ms,
            speaker_key=speaker_key,
            text=speech_text,
            payload=_speech_payload(segment),
            import_key=f"{source.id}:transcript:speech:{index}",
            created_at=now,
            updated_at=now,
        ),
        False,
    )


def _visual_item(
    *,
    recording_id: UUID,
    revision_id: UUID,
    source: RecordingSource,
    observation: Mapping[str, object],
    index: int,
    now: datetime,
) -> TimelineItem:
    timestamp = _as_int(observation.get("timestamp_ms", observation.get("timestampMs"))) or 0
    return TimelineItem(
        timeline_revision_id=revision_id,
        recording_id=recording_id,
        source_id=source.id,
        kind=TimelineItemKind.VISUAL,
        start_ms=timestamp + source.offset_ms,
        end_ms=None,
        text=_visual_text(observation),
        payload=_visual_payload(observation),
        import_key=f"{source.id}:timeline:visual:{index}",
        created_at=now,
        updated_at=now,
    )


__all__ = ["begin_timeline_import", "import_source_artifacts", "publish_timeline_revision"]
