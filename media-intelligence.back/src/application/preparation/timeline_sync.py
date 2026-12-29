import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from operator import itemgetter
from uuid import UUID

from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found
from ddf.domain.utils import apply_changes

from src.application.media import MediaJobResultSummary, MediaProcessingJob, media_client
from src.application.progress import progress_tracker, stage_recording_progress
from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.application.timeline import TimelineRevisionRepository
from src.application.timeline.importers import (
    stream_transcript_into_timeline,
    stream_visual_ndjson_into_timeline,
)
from src.domain.recordings import (
    PreparationStage,
    Recording,
    RecordingPreparation,
    RecordingSource,
)
from src.domain.timeline import (
    TimelineItem,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)

from .dtos import ImportTimelineResultDTO, MediaJobStateDTO, PreparationTargetDTO

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _ResolvedSourceJob:
    position: int
    source: RecordingSource
    job: MediaProcessingJob
    summary: MediaJobResultSummary


def _resolve_artifact_id(job: MediaProcessingJob, summary: MediaJobResultSummary, artifact_type: str) -> UUID | None:
    for artifact in job.artifacts:
        if artifact.type == artifact_type:
            return artifact.id

    if artifact_type == "transcript":
        return summary.transcript_asset_id

    if artifact_type == "timeline":
        return summary.timeline_asset_id

    return None


async def _collect_ready_source_jobs(
    recording: Recording,
    preparation: RecordingPreparation,
) -> tuple[list[_ResolvedSourceJob], list[dict[str, object]], str | None]:
    source_by_id = {source.id: source for source in recording.sources}
    ready: list[_ResolvedSourceJob] = []
    media_limitations: list[dict[str, object]] = []
    first_failure_code: str | None = None

    for raw_entry in preparation.media_jobs:
        state = MediaJobStateDTO.model_validate(raw_entry)
        if (source := source_by_id.get(state.source_id)) is None:
            continue

        job = await media_client.get_processing_job(state.asset_id, state.job_id)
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

        summary = MediaJobResultSummary.model_validate(job.result or {})
        if summary.partial or summary.failed_inferences_count > 0:
            media_limitations.append(
                {
                    "source_id": str(source.id),
                    "job_id": str(job.id),
                    "operation": job.operation,
                    "partial": True,
                    "failed_inferences_count": summary.failed_inferences_count,
                    "selection_budget_exhausted": summary.selection_budget_exhausted,
                },
            )
        ready.append(
            _ResolvedSourceJob(
                position=source.position,
                source=source,
                job=job,
                summary=summary,
            ),
        )

    ready.sort(key=lambda item: item.position)
    return ready, media_limitations, first_failure_code


def _apply_sources_metadata(
    recording: Recording,
    ready_jobs: list[_ResolvedSourceJob],
    *,
    now: datetime,
) -> None:
    detected_language = recording.language
    for resolved in ready_jobs:
        if resolved.summary.duration_ms is not None and resolved.summary.duration_ms > 0:
            recording.apply_source_duration(
                source_id=resolved.source.id,
                duration_ms=resolved.summary.duration_ms,
                now=now,
            )
        if detected_language is None and resolved.summary.language and resolved.summary.language.strip():
            detected_language = resolved.summary.language.strip().lower()

    if recording.language is None and detected_language is not None:
        apply_changes(recording, language=detected_language)


async def _get_or_reset_building_revision(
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


async def _import_source_streams(
    resolved: _ResolvedSourceJob,
    *,
    recording_id: UUID,
    revision_id: UUID,
    flush_batch: Callable[[list[TimelineItem]], Awaitable[None]],
    media_limitations: list[dict[str, object]],
    now: datetime,
) -> tuple[TimelineRevisionSource, bool]:
    source, job, summary = resolved.source, resolved.job, resolved.summary
    transcript_asset_id = _resolve_artifact_id(job, summary, "transcript")
    timeline_asset_id = _resolve_artifact_id(job, summary, "timeline")
    speaker_overlaps: tuple[dict[str, object], ...] = ()
    imported_any = False

    if transcript_asset_id is not None:
        try:
            grant = await media_client.resolve_download(transcript_asset_id)
            transcript_summary = await stream_transcript_into_timeline(
                media_client.stream_asset(grant),
                timeline_revision_id=revision_id,
                recording_id=recording_id,
                source=source,
                flush_batch=flush_batch,
                now=now,
            )
            speaker_overlaps = transcript_summary.speaker_overlaps
            imported_any = True
        except Exception as exc:
            logger.warning("Failed to import transcript artifact %s: %s", transcript_asset_id, exc)
            media_limitations.append(
                {"source_id": str(source.id), "artifact": "transcript", "reason": "artifact_import_failed"},
            )

    if timeline_asset_id is not None:
        try:
            grant = await media_client.resolve_download(timeline_asset_id)
            await stream_visual_ndjson_into_timeline(
                media_client.stream_asset(grant),
                timeline_revision_id=revision_id,
                recording_id=recording_id,
                source=source,
                flush_batch=flush_batch,
                now=now,
            )
            imported_any = True
        except Exception as exc:
            logger.warning("Failed to import visual timeline artifact %s: %s", timeline_asset_id, exc)
            media_limitations.append(
                {"source_id": str(source.id), "artifact": "timeline", "reason": "artifact_import_failed"},
            )

    rev_source = TimelineRevisionSource(
        timeline_revision_id=revision_id,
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
    target: PreparationTargetDTO,
    *,
    heartbeat: Callable[[], None] | None = None,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    uow: UnitOfWork,
) -> ImportTimelineResultDTO:
    """Потоково собирает ``TimelineRevision`` из готовых артефактов ``dio.media.srv``."""

    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        target.preparation_id,
        RecordingPreparation,
    )
    recording = await get_or_raise_not_found(
        recording_repository.read_for_update,
        target.recording_id,
        Recording,
    )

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

    ready_jobs, media_limitations, first_failure_code = await _collect_ready_source_jobs(recording, preparation)
    if not ready_jobs:
        return ImportTimelineResultDTO(failure_code=first_failure_code or "media_processing_failed")

    _apply_sources_metadata(recording, ready_jobs, now=now)
    revision = await _get_or_reset_building_revision(
        recording,
        preparation,
        timeline_repository=timeline_repository,
        now=now,
    )

    async def _flush_batch(items: list[TimelineItem]) -> None:
        await timeline_repository.add_items(items)
        if heartbeat is not None:
            heartbeat()

    results = [
        await _import_source_streams(
            resolved,
            recording_id=recording.id,
            revision_id=revision.id,
            flush_batch=_flush_batch,
            media_limitations=media_limitations,
            now=now,
        )
        for resolved in ready_jobs
    ]
    if not any(map(itemgetter(1), results)):
        return ImportTimelineResultDTO(failure_code=first_failure_code or "no_importable_media_artifacts")

    await timeline_repository.add_sources([rev_source for rev_source, _ in results])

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

    total_duration_ms = max(((s.offset_ms + (s.duration_ms or 0)) for s in recording.sources), default=0)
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


__all__ = ["import_timeline"]
