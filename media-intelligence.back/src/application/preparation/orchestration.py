import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from uuid import UUID

from ddf.application.events import EventStore
from ddf.application.exceptions import NotFoundError
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found
from ddf.domain.utils import apply_changes

from src.application.common.events import persist_domain_events
from src.application.media import MediaProcessingJob, media_client
from src.application.progress import (
    build_media_progress_snapshot,
    stage_recording_progress,
    terminal_recording_progress,
    progress_tracker,
)
from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.application.subtitles import SubtitleTrackRepository
from src.application.subtitles.segmenter import segment_speech_items_to_cues
from src.application.timeline import TimelineRevisionRepository
from src.application.timeline.chapters import build_chapters_for_timeline
from src.application.timeline.importers import stream_transcript_into_timeline, stream_visual_ndjson_into_timeline
from src.domain.recordings import (
    PreparationStage,
    PreparationStatus,
    Recording,
    RecordingPreparation,
    RecordingSource,
)
from src.domain.subtitles import SubtitleTrack, SubtitleTrackKind, SubtitleTrackStatus
from src.domain.timeline import (
    TimelineChaptersPublished,
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)

from .dtos import DispatchedMediaJobDTO, ImportTimelineResultDTO
from .planner import plan_source_job

logger = logging.getLogger(__name__)


def _to_dispatched_dto(entry: Mapping[str, object]) -> DispatchedMediaJobDTO:
    failure_raw = entry.get("failure_code")
    return DispatchedMediaJobDTO(
        job_id=UUID(str(entry["job_id"])),
        asset_id=UUID(str(entry["asset_id"])),
        source_id=UUID(str(entry["source_id"])),
        operation=str(entry["operation"]),
        status=str(entry.get("status") or "pending"),
        failure_code=str(failure_raw) if failure_raw is not None else None,
    )


def _extract_artifact_id(job: MediaProcessingJob, artifact_type: str) -> UUID | None:
    for artifact in job.artifacts:
        if artifact.type == artifact_type:
            return artifact.id

    if job.result is None:
        return None

    camel_key = f"{artifact_type}AssetId"
    snake_key = f"{artifact_type}_asset_id"

    raw = job.result.get(camel_key) or job.result.get(snake_key)

    if raw is None:
        return None

    try:
        return UUID(str(raw))
    except ValueError:
        return None


def _extract_int(data: Mapping[str, object] | None, *keys: str) -> int | None:
    if data is None:
        return None

    for key in keys:
        val = data.get(key)
        if isinstance(val, int) and not isinstance(val, bool):
            return val

    return None


async def start_media_jobs(
    recording_id: UUID,
    preparation_id: UUID,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> tuple[DispatchedMediaJobDTO, ...]:
    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        preparation_id,
        RecordingPreparation,
    )

    if preparation.status.is_terminal:
        return tuple(_to_dispatched_dto(entry) for entry in preparation.media_jobs)

    recording = await get_or_raise_not_found(recording_repository.read, recording_id, Recording)

    now = datetime.now(UTC)

    if preparation.status is PreparationStatus.PENDING:
        preparation.start(now=now)

    existing_by_source: dict[str, dict[str, object]] = {
        str(entry["source_id"]): dict(entry) for entry in preparation.media_jobs if "source_id" in entry
    }

    ordered_sources = sorted(recording.sources, key=lambda s: s.position)
    jobs_entries: list[dict[str, object]] = []

    for source in ordered_sources:
        source_key = str(source.id)

        if (existing := existing_by_source.get(source_key)) is not None:
            jobs_entries.append(existing)
            continue

        operation, params = plan_source_job(source, effort=preparation.effort, language=recording.language)
        created_job = await media_client.create_processing_job(source.asset_id, operation=operation, params=params)

        jobs_entries.append(
            {
                "job_id": str(created_job.id),
                "asset_id": str(source.asset_id),
                "source_id": source_key,
                "operation": operation,
                "status": created_job.status,
                "failure_code": created_job.failure_code,
            },
        )

    apply_changes(preparation, stage=PreparationStage.PROCESSING_MEDIA, media_jobs=tuple(jobs_entries))
    await preparation_repository.update(preparation)
    await uow.commit()

    snapshot = build_media_progress_snapshot(preparation, now=now)
    await progress_tracker.publish(snapshot)
    return tuple(_to_dispatched_dto(entry) for entry in jobs_entries)


async def reconcile_media_jobs(
    preparation_id: UUID,
    *,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> tuple[DispatchedMediaJobDTO, ...]:
    """Страховочный опрос ``dio.media.srv`` на случай потери сообщения в брокере или гонки при старте."""

    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        preparation_id,
        RecordingPreparation,
    )

    if preparation.status.is_terminal:
        return tuple(_to_dispatched_dto(entry) for entry in preparation.media_jobs)

    changed = False
    updated_entries: list[dict[str, object]] = []

    for raw_entry in preparation.media_jobs:
        entry = dict(raw_entry)
        dto = _to_dispatched_dto(entry)
        if dto.is_terminal:
            updated_entries.append(entry)
            continue

        remote_job = await media_client.get_processing_job(dto.asset_id, dto.job_id)
        if remote_job.status != dto.status or remote_job.failure_code != dto.failure_code:
            entry["status"] = remote_job.status
            if remote_job.failure_code is not None:
                entry["failure_code"] = remote_job.failure_code
            changed = True
        updated_entries.append(entry)

    if changed:
        now = datetime.now(UTC)
        apply_changes(preparation, media_jobs=tuple(updated_entries))
        await preparation_repository.update(preparation)
        await uow.commit()
        await progress_tracker.publish(build_media_progress_snapshot(preparation, now=now))

    return tuple(_to_dispatched_dto(entry) for entry in updated_entries)


async def _fetch_source_jobs(
    recording: Recording,
    preparation: RecordingPreparation,
) -> tuple[list[tuple[RecordingSource, MediaProcessingJob]], list[dict[str, object]], str | None]:
    source_by_id = {source.id: source for source in recording.sources}
    ready_pairs: list[tuple[RecordingSource, MediaProcessingJob]] = []
    media_limitations: list[dict[str, object]] = []
    first_failure_code: str | None = None

    for entry in preparation.media_jobs:
        dto = _to_dispatched_dto(entry)
        source = source_by_id.get(dto.source_id)
        if source is None:
            continue

        job = await media_client.get_processing_job(dto.asset_id, dto.job_id)
        if job.status != "succeeded":
            code = job.failure_code or f"job_{job.status}"
            if first_failure_code is None:
                first_failure_code = code
            media_limitations.append(
                {
                    "source_id": str(source.id),
                    "job_id": str(job.id),
                    "operation": job.operation,
                    "status": job.status,
                    "failure_code": code,
                },
            )
            continue

        result = job.result or {}
        if (
            bool(result.get("partial"))
            or (_extract_int(result, "failedInferencesCount", "failed_inferences_count") or 0) > 0
        ):
            media_limitations.append(
                {
                    "source_id": str(source.id),
                    "job_id": str(job.id),
                    "operation": job.operation,
                    "partial": True,
                    "failed_inferences_count": _extract_int(
                        result,
                        "failedInferencesCount",
                        "failed_inferences_count",
                    )
                    or 0,
                    "selection_budget_exhausted": bool(
                        result.get("selectionBudgetExhausted") or result.get("selection_budget_exhausted"),
                    ),
                },
            )
        ready_pairs.append((source, job))

    ready_pairs.sort(key=lambda pair: pair[0].position)
    return ready_pairs, media_limitations, first_failure_code


async def _prepare_timeline_revision(
    recording: Recording,
    preparation: RecordingPreparation,
    *,
    timeline_repository: TimelineRevisionRepository,
    now: datetime,
) -> TimelineRevision:
    if preparation.timeline_revision_id is not None:
        existing = await timeline_repository.read_for_update(preparation.timeline_revision_id)
        if existing is not None:
            if existing.status is TimelineRevisionStatus.BUILDING:
                await timeline_repository.clear_revision_contents(existing.id)
            return existing

    revision = TimelineRevision(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        previous_revision_id=recording.current_timeline_revision_id,
        created_at=now,
        updated_at=now,
    )
    await timeline_repository.create(revision)
    return revision


def _apply_ready_sources_metadata(
    recording: Recording,
    ready_pairs: list[tuple[RecordingSource, MediaProcessingJob]],
    *,
    now: datetime,
) -> None:
    detected_language: str | None = recording.language
    for source, job in ready_pairs:
        duration_ms = _extract_int(job.result, "durationMs", "duration_ms")
        if duration_ms is not None and duration_ms > 0:
            recording.apply_source_duration(source_id=source.id, duration_ms=duration_ms, now=now)

        if detected_language is None and job.result is not None:
            raw_lang = job.result.get("language")
            if isinstance(raw_lang, str) and raw_lang.strip():
                detected_language = raw_lang.strip().lower()

    if recording.language is None and detected_language is not None:
        apply_changes(recording, language=detected_language)


async def _import_single_source_artifacts(
    *,
    recording: Recording,
    revision: TimelineRevision,
    source: RecordingSource,
    job: MediaProcessingJob,
    flush_batch: Callable[[list[TimelineItem]], object],
    media_limitations: list[dict[str, object]],
    now: datetime,
) -> tuple[TimelineRevisionSource, bool]:
    transcript_asset_id = _extract_artifact_id(job, "transcript")
    timeline_asset_id = _extract_artifact_id(job, "timeline")
    speaker_overlaps: tuple[dict[str, object], ...] = ()
    imported_any = False

    if transcript_asset_id is not None:
        try:
            grant = await media_client.resolve_download(transcript_asset_id)
            summary = await stream_transcript_into_timeline(
                media_client.stream_asset(grant),
                timeline_revision_id=revision.id,
                recording_id=recording.id,
                source=source,
                flush_batch=flush_batch,  # type: ignore[arg-type]
                now=now,
            )
            speaker_overlaps = summary.speaker_overlaps
            imported_any = True
        except Exception as exc:
            logger.warning("Failed to import transcript artifact %s: %s", transcript_asset_id, exc)
            media_limitations.append(
                {
                    "source_id": str(source.id),
                    "artifact": "transcript",
                    "reason": "artifact_import_failed",
                },
            )

    if timeline_asset_id is not None:
        try:
            grant = await media_client.resolve_download(timeline_asset_id)
            await stream_visual_ndjson_into_timeline(
                media_client.stream_asset(grant),
                timeline_revision_id=revision.id,
                recording_id=recording.id,
                source=source,
                flush_batch=flush_batch,  # type: ignore[arg-type]
                now=now,
            )
            imported_any = True
        except Exception as exc:
            logger.warning("Failed to import visual timeline artifact %s: %s", timeline_asset_id, exc)
            media_limitations.append(
                {
                    "source_id": str(source.id),
                    "artifact": "timeline",
                    "reason": "artifact_import_failed",
                },
            )

    rev_source = TimelineRevisionSource(
        timeline_revision_id=revision.id,
        source_id=source.id,
        position=source.position,
        offset_ms=source.offset_ms,
        duration_ms=source.duration_ms,
        processing_job_id=job.id,
        transcript_asset_id=transcript_asset_id,
        timeline_asset_id=timeline_asset_id,
        speaker_overlaps=speaker_overlaps,
        created_at=now,
        updated_at=now,
    )
    return rev_source, imported_any


async def import_timeline(
    recording_id: UUID,
    preparation_id: UUID,
    *,
    heartbeat: Callable[[], None] | None = None,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    uow: UnitOfWork,
) -> ImportTimelineResultDTO:
    """Потоково собирает ``TimelineRevision`` из готовых артефактов ``dio.media.srv``."""

    if (preparation := await preparation_repository.read_for_update(preparation_id)) is None:
        raise NotFoundError(f"Preparation {preparation_id} not found.")
    if (recording := await recording_repository.read_for_update(recording_id)) is None:
        raise NotFoundError(f"Recording {recording_id} not found.")

    now = datetime.now(UTC)
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.IMPORTING_TIMELINE,
            percent=71,
            message="Потоковый импорт и нормализация временной шкалы",
            now=now,
        ),
    )

    ready_pairs, media_limitations, first_failure_code = await _fetch_source_jobs(recording, preparation)
    if not ready_pairs:
        return ImportTimelineResultDTO(failure_code=first_failure_code or "media_processing_failed")

    _apply_ready_sources_metadata(recording, ready_pairs, now=now)

    revision = await _prepare_timeline_revision(
        recording,
        preparation,
        timeline_repository=timeline_repository,
        now=now,
    )

    async def _flush_batch(items: list[TimelineItem]) -> None:
        await timeline_repository.add_items(items)
        if heartbeat is not None:
            heartbeat()

    revision_sources: list[TimelineRevisionSource] = []
    any_artifact_imported = False

    for source, job in ready_pairs:
        rev_source, imported_source = await _import_single_source_artifacts(
            recording=recording,
            revision=revision,
            source=source,
            job=job,
            flush_batch=_flush_batch,
            media_limitations=media_limitations,
            now=now,
        )
        revision_sources.append(rev_source)
        any_artifact_imported = any_artifact_imported or imported_source

    if not any_artifact_imported:
        return ImportTimelineResultDTO(failure_code=first_failure_code or "no_importable_media_artifacts")

    await timeline_repository.add_sources(revision_sources)

    merged_limitations = dict(preparation.limitations)
    if media_limitations:
        merged_limitations["media"] = media_limitations

    apply_changes(
        preparation,
        stage=PreparationStage.IMPORTING_TIMELINE,
        timeline_revision_id=revision.id,
        limitations=merged_limitations,
    )
    await recording_repository.update(recording)
    await preparation_repository.update(preparation)
    await uow.commit()

    total_duration_ms = max(
        ((s.offset_ms + (s.duration_ms or 0)) for s in recording.sources),
        default=0,
    )
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.IMPORTING_TIMELINE,
            percent=78,
            message="Временная шкала собрана",
            now=datetime.now(UTC),
        ),
    )
    return ImportTimelineResultDTO(
        timeline_revision_id=revision.id,
        duration_ms=total_duration_ms,
        language=recording.language,
    )


async def build_subtitles(
    recording_id: UUID,
    preparation_id: UUID,
    timeline_revision_id: UUID,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    subtitle_repository: SubtitleTrackRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> UUID:
    if (preparation := await preparation_repository.read_for_update(preparation_id)) is None:
        raise NotFoundError(f"Preparation {preparation_id} not found.")
    if (recording := await recording_repository.read(recording_id)) is None:
        raise NotFoundError(f"Recording {recording_id} not found.")

    now = datetime.now(UTC)
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_SUBTITLES,
            percent=79,
            message="Формирование оригинальной дорожки субтитров",
            now=now,
        ),
    )

    existing_tracks = await subtitle_repository.list_by_timeline_revision(timeline_revision_id)
    if (
        existing_original := next((t for t in existing_tracks if t.kind is SubtitleTrackKind.ORIGINAL), None)
    ) is not None:
        apply_changes(
            preparation,
            stage=PreparationStage.BUILDING_SUBTITLES,
            original_subtitle_track_id=existing_original.id,
        )
        await preparation_repository.update(preparation)
        await uow.commit()
        return existing_original.id

    speech_items = await timeline_repository.list_items(timeline_revision_id, kind=TimelineItemKind.SPEECH)
    track = SubtitleTrack(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        timeline_revision_id=timeline_revision_id,
        kind=SubtitleTrackKind.ORIGINAL,
        language=recording.language or "und",
        status=SubtitleTrackStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    cues = segment_speech_items_to_cues(track.id, speech_items, now=now)
    track.mark_ready(cues_count=len(cues), now=now)

    await subtitle_repository.create(track)
    await subtitle_repository.replace_cues(track.id, cues)

    apply_changes(
        preparation,
        stage=PreparationStage.BUILDING_SUBTITLES,
        original_subtitle_track_id=track.id,
    )
    await preparation_repository.update(preparation)
    await persist_domain_events(track, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_SUBTITLES,
            percent=82,
            message=f"Субтитры готовы ({len(cues)} титров)",
            now=datetime.now(UTC),
        ),
    )
    return track.id


async def build_chapters(
    recording_id: UUID,
    preparation_id: UUID,
    timeline_revision_id: UUID,
    *,
    duration_ms: int,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> int:
    if (preparation := await preparation_repository.read_for_update(preparation_id)) is None:
        raise NotFoundError(f"Preparation {preparation_id} not found.")
    if (recording := await recording_repository.read(recording_id)) is None:
        raise NotFoundError(f"Recording {recording_id} not found.")
    if (revision := await timeline_repository.read_for_update(timeline_revision_id)) is None:
        raise NotFoundError(f"TimelineRevision {timeline_revision_id} not found.")

    now = datetime.now(UTC)
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_CHAPTERS,
            percent=85,
            message="Разбиение записи на смысловые главы",
            now=now,
        ),
    )

    items = await timeline_repository.list_items(timeline_revision_id)
    chapters, chapter_limitation = await build_chapters_for_timeline(
        recording,
        timeline_revision_id=timeline_revision_id,
        items=items,
        duration_ms=duration_ms,
        now=now,
    )
    await timeline_repository.replace_chapters(timeline_revision_id, chapters)

    revision.register_event(
        TimelineChaptersPublished(
            recording_id=recording.id,
            timeline_revision_id=timeline_revision_id,
            chapters_count=len(chapters),
            occurred_on=now,
        ),
    )

    merged_limitations = dict(preparation.limitations)
    if chapter_limitation is not None:
        merged_limitations["chapters"] = chapter_limitation

    apply_changes(
        preparation,
        stage=PreparationStage.BUILDING_CHAPTERS,
        limitations=merged_limitations,
    )
    await timeline_repository.update(revision)
    await preparation_repository.update(preparation)
    await persist_domain_events(revision, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_CHAPTERS,
            percent=95,
            message=f"Оглавление сформировано ({len(chapters)} глав)",
            now=datetime.now(UTC),
        ),
    )
    return len(chapters)


async def complete_preparation(
    recording_id: UUID,
    preparation_id: UUID,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> None:
    if (preparation := await preparation_repository.read_for_update(preparation_id)) is None:
        raise NotFoundError(f"Preparation {preparation_id} not found.")

    if preparation.status is PreparationStatus.SUCCEEDED:
        return

    if (recording := await recording_repository.read_for_update(recording_id)) is None:
        raise NotFoundError(f"Recording {recording_id} not found.")

    if (timeline_revision_id := preparation.timeline_revision_id) is None:
        raise NotFoundError(f"Preparation {preparation_id} has no timeline_revision_id.")

    if (revision := await timeline_repository.read_for_update(timeline_revision_id)) is None:
        raise NotFoundError(f"TimelineRevision {timeline_revision_id} not found.")

    now = datetime.now(UTC)
    if revision.status is TimelineRevisionStatus.BUILDING:
        revision.publish(now=now)

    preparation.complete(now=now)
    recording.complete_preparation(
        preparation_id=preparation.id,
        timeline_revision_id=revision.id,
        speaker_revision_id=preparation.speaker_revision_id,
        limitations=preparation.limitations or None,
        now=now,
    )

    await timeline_repository.update(revision)
    await preparation_repository.update(preparation)
    await recording_repository.update(recording)
    await persist_domain_events(revision, recording, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        terminal_recording_progress(
            recording.id,
            status=recording.status,
            message="Подготовка записи завершена",
            now=now,
        ),
    )


async def fail_preparation(
    recording_id: UUID,
    preparation_id: UUID,
    *,
    failure_code: str,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> None:
    if (preparation := await preparation_repository.read_for_update(preparation_id)) is None:
        return

    if preparation.status.is_terminal:
        return

    if (recording := await recording_repository.read_for_update(recording_id)) is None:
        return

    now = datetime.now(UTC)
    aggregates_with_events: list[TimelineRevision | Recording] = []

    if preparation.timeline_revision_id is not None:
        revision = await timeline_repository.read_for_update(preparation.timeline_revision_id)
        if revision is not None and revision.status is TimelineRevisionStatus.BUILDING:
            revision.fail(now=now)
            await timeline_repository.update(revision)
            aggregates_with_events.append(revision)

    preparation.fail(failure_code=failure_code, now=now)
    if recording.active_preparation_id == preparation.id:
        recording.fail_preparation(
            preparation_id=preparation.id,
            failure_code=failure_code,
            now=now,
        )
        await recording_repository.update(recording)
        aggregates_with_events.append(recording)

    await preparation_repository.update(preparation)
    if aggregates_with_events:
        await persist_domain_events(*aggregates_with_events, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        terminal_recording_progress(
            recording.id,
            status=recording.status,
            message=f"Не удалось подготовить запись ({failure_code})",
            now=now,
        ),
    )


__all__ = [
    "build_chapters",
    "build_subtitles",
    "complete_preparation",
    "fail_preparation",
    "import_timeline",
    "reconcile_media_jobs",
    "start_media_jobs",
]
