"""Команды запуска подготовки и шаги, которые выполняет Temporal worker."""

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from ddf.application.exceptions import NotFoundError
from ddf.application.outbox import OutboxStore, save_events_to_outbox
from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found

from src.application.auth import AuthUser
from src.application.media import (
    AssetStatus,
    MediaAssetRepository,
    MediaProcessingJob,
    MediaProcessingRepository,
    TranscriptionJobResult,
    VideoAnalysisJobResult,
)
from src.application.recordings.access import read_owned_recording
from src.application.recordings.repositories import RecordingRepository
from src.application.timeline.repositories import TimelineRevisionRepository
from src.domain.recordings import Recording, RecordingSource, RecordingStatus
from src.domain.timeline import TimelineRevisionStatus

from .dtos import PreparationPlan, PreparationPollResult, StartPreparationDTO
from .exceptions import PreparationFailedError
from .planner import PreparationPlanner, planned_operation, source_jobs_by_id

_TERMINAL_JOB_STATUSES = frozenset({"succeeded", "failed", "cancelled"})
_PLANNER = PreparationPlanner()


def _now() -> datetime:
    return datetime.now(UTC)


def _require_source(recording: Recording, source_id: UUID) -> RecordingSource:
    source = next((item for item in recording.sources if item.id == source_id), None)
    if source is None:
        raise NotFoundError(f"Recording source {source_id!r} was not found.")
    return source


def _preparation_mapping(recording: Recording) -> dict[str, object]:
    return dict(recording.preparation or {})


def _jobs_payload(recording: Recording) -> list[dict[str, object]]:
    jobs = _preparation_mapping(recording).get("jobs")
    if isinstance(jobs, list):
        return [dict(item) for item in jobs if isinstance(item, dict)]
    return []


def _limitations_payload(recording: Recording) -> dict[str, object]:
    stored = _preparation_mapping(recording).get("limitations")
    if isinstance(stored, dict):
        return dict(stored)
    return {"reasons": [], "sources": []}


def _append_limitation(recording: Recording, *, source_id: UUID, reason: str) -> dict[str, object]:
    limitations = _limitations_payload(recording)
    raw_reasons = limitations.get("reasons")
    reasons = [str(item) for item in raw_reasons] if isinstance(raw_reasons, list) else []
    if reason not in reasons:
        reasons.append(reason)
    limitations["reasons"] = reasons

    sources = limitations.get("sources")
    source_entries: list[dict[str, object]] = (
        [dict(item) for item in sources if isinstance(item, dict)] if isinstance(sources, list) else []
    )
    current = next((item for item in source_entries if str(item.get("sourceId")) == str(source_id)), None)
    if current is None:
        current = {"sourceId": str(source_id), "reasons": []}
        source_entries.append(current)

    raw_source_reasons = current.get("reasons")
    source_reasons = [str(item) for item in raw_source_reasons] if isinstance(raw_source_reasons, list) else []
    if reason not in source_reasons:
        source_reasons.append(reason)
    current["reasons"] = source_reasons
    limitations["sources"] = source_entries
    return limitations


def _upsert_job(recording: Recording, snapshot: Mapping[str, object]) -> list[dict[str, object]]:
    jobs = _jobs_payload(recording)
    source_id = str(snapshot["sourceId"])
    replaced = False
    updated: list[dict[str, object]] = []
    for item in jobs:
        if str(item.get("sourceId")) == source_id:
            merged = dict(item)
            merged.update(dict(snapshot))
            updated.append(merged)
            replaced = True
        else:
            updated.append(item)
    if not replaced:
        updated.append(dict(snapshot))
    return updated


async def _read_recording_for_update(recording_id: UUID, *, recording_repository: RecordingRepository) -> Recording:
    return await get_or_raise_not_found(recording_repository.read_for_update, recording_id, Recording)


async def start_preparation(
    auth: AuthUser,
    recording_id: UUID,
    dto: StartPreparationDTO,
    *,
    recording_repository: RecordingRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> Recording:
    """Переводит запись в processing и фиксирует снимок подготовки до запуска workflow."""

    recording = await read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )

    preparation: dict[str, object] = {"stage": "queued", "jobs": []}
    if dto.analysis_profile_version_id is not None:
        preparation["analysisProfileVersionId"] = str(dto.analysis_profile_version_id)

    recording.start_preparation(preparation=preparation, now=_now())
    await recording_repository.update(recording)
    await save_events_to_outbox(outbox, recording)
    await uow.commit()
    return recording


async def inspect_preparation(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
) -> dict[str, object]:
    """Читает снимок записи для идемпотентного старта workflow."""

    recording = await get_or_raise_not_found(recording_repository.read, recording_id, Recording)
    return {
        "status": recording.status.value,
        "ready": recording.status in {RecordingStatus.READY, RecordingStatus.PARTIAL},
        "failed": recording.status is RecordingStatus.FAILED,
        "timelineRevisionId": None
        if recording.current_timeline_revision_id is None
        else str(recording.current_timeline_revision_id),
        "speakerRevisionId": None
        if recording.current_speaker_revision_id is None
        else str(recording.current_speaker_revision_id),
        "preparation": _preparation_mapping(recording),
    }


async def mark_preparation_stage(
    recording_id: UUID,
    *,
    stage: str,
    extra: Mapping[str, object] | None = None,
    recording_repository: RecordingRepository,
    uow: UnitOfWork,
) -> None:
    """Сохраняет этап подготовки, который читает UI через GET записи."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    if recording.status is not RecordingStatus.PROCESSING:
        return

    recording.mark_preparation_stage(stage=stage, now=_now(), extra=extra)
    await recording_repository.update(recording)
    await uow.commit()


async def load_preparation_plan(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
) -> PreparationPlan:
    """Строит план Media jobs по источникам текущей записи."""

    recording = await get_or_raise_not_found(recording_repository.read, recording_id, Recording)
    return PreparationPlan(
        recording_id=recording.id,
        language=recording.language,
        sources=_PLANNER.plan_recording(recording),
    )


async def ensure_source_processing_job(
    recording_id: UUID,
    source_id: UUID,
    *,
    recording_repository: RecordingRepository,
    media_asset_repository: MediaAssetRepository,
    media_processing_repository: MediaProcessingRepository,
    uow: UnitOfWork,
) -> PreparationPollResult:
    """Создаёт или переиспользует Media job источника и пишет его id в снимок подготовки."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    source = _require_source(recording, source_id)
    existing = source_jobs_by_id(recording.preparation).get(str(source_id))
    if existing and existing.get("jobId"):
        job = await media_processing_repository.get_processing_job(source.asset_id, UUID(str(existing["jobId"])))
        return _poll_result(source_id, job)

    asset = await media_asset_repository.get_asset(source.asset_id)
    if asset.status is not AssetStatus.READY:
        raise PreparationFailedError(recording_id, reason=f"asset {source.asset_id} is not ready")

    plan = _PLANNER.plan_source(recording, source)
    job = await media_processing_repository.create_processing_job(
        source.asset_id,
        operation=planned_operation(plan),
        params=plan.params,
    )
    jobs = _upsert_job(
        recording,
        {
            "sourceId": str(source.id),
            "assetId": str(source.asset_id),
            "jobId": str(job.id),
            "operation": job.operation,
            "status": job.status,
        },
    )
    recording.mark_preparation_stage(stage="processing_media", now=_now(), extra={"jobs": jobs})
    await recording_repository.update(recording)
    await uow.commit()
    return _poll_result(source_id, job)


async def poll_source_processing_job(
    recording_id: UUID,
    source_id: UUID,
    *,
    recording_repository: RecordingRepository,
    media_processing_repository: MediaProcessingRepository,
    uow: UnitOfWork,
) -> PreparationPollResult:
    """Опрашивает Media job и обновляет его статус в снимке подготовки."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    source = _require_source(recording, source_id)
    stored = source_jobs_by_id(recording.preparation).get(str(source_id))
    if stored is None or stored.get("jobId") is None:
        raise PreparationFailedError(recording_id, reason=f"processing job for source {source_id} is missing")

    job = await media_processing_repository.get_processing_job(source.asset_id, UUID(str(stored["jobId"])))
    jobs = _upsert_job(
        recording,
        {
            "sourceId": str(source.id),
            "assetId": str(source.asset_id),
            "jobId": str(job.id),
            "operation": job.operation,
            "status": job.status,
        },
    )
    if recording.status is RecordingStatus.PROCESSING:
        recording.mark_preparation_stage(stage="processing_media", now=_now(), extra={"jobs": jobs})
        await recording_repository.update(recording)
        await uow.commit()
    return _poll_result(source_id, job)


async def apply_source_job_result(
    recording_id: UUID,
    source_id: UUID,
    *,
    recording_repository: RecordingRepository,
    media_processing_repository: MediaProcessingRepository,
    uow: UnitOfWork,
) -> None:
    """Берёт длительность из результата Media и пересчитывает смещения источников."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    source = _require_source(recording, source_id)
    stored = source_jobs_by_id(recording.preparation).get(str(source_id))
    if stored is None or stored.get("jobId") is None:
        raise PreparationFailedError(recording_id, reason=f"processing job for source {source_id} is missing")

    job = await media_processing_repository.get_processing_job(source.asset_id, UUID(str(stored["jobId"])))
    if job.status != "succeeded" or job.result is None:
        raise PreparationFailedError(
            recording_id,
            reason=f"job {job.id} finished with status {job.status!r}",
        )

    duration_ms, limitations = _duration_and_limitations(job)
    if duration_ms <= 0:
        raise PreparationFailedError(recording_id, reason=f"job {job.id} returned empty duration")

    recording.apply_source_duration(source_id=source.id, duration_ms=duration_ms, now=_now())
    await recording_repository.update(recording)

    merged_limitations = _limitations_payload(recording)
    for reason in limitations:
        merged_limitations = _append_limitation(recording, source_id=source.id, reason=reason)
        recording.preparation = {**_preparation_mapping(recording), "limitations": merged_limitations}

    extra: dict[str, object] = {
        "jobs": _upsert_job(
            recording,
            {
                "sourceId": str(source.id),
                "assetId": str(source.asset_id),
                "jobId": str(job.id),
                "operation": job.operation,
                "status": job.status,
            },
        ),
        "limitations": merged_limitations,
    }
    recording.mark_preparation_stage(stage="processing_media", now=_now(), extra=extra)
    await recording_repository.update(recording)
    await uow.commit()


async def complete_preparation_run(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> None:
    """Публикует готовую запись после Timeline и первого прохода спикеров."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    if recording.status in {RecordingStatus.READY, RecordingStatus.PARTIAL}:
        return
    if recording.status is not RecordingStatus.PROCESSING:
        raise PreparationFailedError(recording_id, reason=f"cannot complete from status {recording.status.value!r}")

    preparation = _preparation_mapping(recording)
    timeline_revision_id = preparation.get("timelineRevisionId")
    speaker_revision_id = preparation.get("speakerRevisionId")
    if timeline_revision_id is None:
        raise PreparationFailedError(recording_id, reason="timeline revision is missing")

    limitations = _limitations_payload(recording)
    reasons = limitations.get("reasons")
    published_limitations = limitations if isinstance(reasons, list) and reasons else None

    recording.mark_preparation_stage(stage="completed", now=_now())
    await recording_repository.update(recording)
    recording.complete_preparation(
        timeline_revision_id=UUID(str(timeline_revision_id)),
        speaker_revision_id=None if speaker_revision_id is None else UUID(str(speaker_revision_id)),
        limitations=published_limitations,
        now=_now(),
    )
    await recording_repository.update(recording)
    await save_events_to_outbox(outbox, recording)
    await uow.commit()


async def fail_preparation_run(
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_revision_repository: TimelineRevisionRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
    reason: str | None = None,
) -> None:
    """Фиксирует жёсткий сбой: закрывает building Timeline и переводит запись в failed."""

    recording = await _read_recording_for_update(recording_id, recording_repository=recording_repository)
    if recording.status is not RecordingStatus.PROCESSING:
        await uow.commit()
        return

    now = _now()
    extra: dict[str, object] = {}
    if reason:
        extra["error"] = reason

    timeline_revision_id = _preparation_mapping(recording).get("timelineRevisionId")
    if timeline_revision_id is not None:
        revision = await timeline_revision_repository.read_for_update(UUID(str(timeline_revision_id)))
        if revision is not None and revision.status is TimelineRevisionStatus.BUILDING:
            revision.fail(now=now)
            await timeline_revision_repository.update(revision)
            await save_events_to_outbox(outbox, revision)

    recording.mark_preparation_stage(stage="failed", now=now, extra=extra or None)
    await recording_repository.update(recording)
    recording.fail_preparation(now=now)
    await recording_repository.update(recording)
    await save_events_to_outbox(outbox, recording)
    await uow.commit()


def _poll_result(source_id: UUID, job: MediaProcessingJob) -> PreparationPollResult:
    return PreparationPollResult(
        source_id=source_id,
        job_id=job.id,
        status=job.status,
        terminal=job.status in _TERMINAL_JOB_STATUSES,
        succeeded=job.status == "succeeded",
    )


def _duration_and_limitations(job: MediaProcessingJob) -> tuple[int, list[str]]:
    result = job.result or {}
    limitations: list[str] = []
    if job.operation == "video_analysis":
        parsed = VideoAnalysisJobResult.model_validate(result)
        if parsed.partial:
            limitations.append("partial_video_analysis")
        if parsed.selection_budget_exhausted:
            limitations.append("selection_budget_exhausted")
        return parsed.duration_ms, limitations

    parsed_audio = TranscriptionJobResult.model_validate(result)
    return parsed_audio.duration_ms, limitations


__all__ = [
    "apply_source_job_result",
    "complete_preparation_run",
    "ensure_source_processing_job",
    "fail_preparation_run",
    "inspect_preparation",
    "load_preparation_plan",
    "mark_preparation_stage",
    "poll_source_processing_job",
    "start_preparation",
]
