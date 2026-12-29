from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from ddf.application.realtime import Room

from src.domain.recordings import PreparationStage, RecordingPreparation, RecordingStatus

from .dtos import ProgressSnapshot, SubtaskProgress

_MEDIA_PERCENT_START = 5
_MEDIA_PERCENT_SPAN = 65


def progress_room(entity_type: str, entity_id: UUID) -> Room:
    return Room(f"{entity_type}.progress:{entity_id}")


def initial_recording_progress(recording_id: UUID, *, now: datetime) -> ProgressSnapshot:
    return ProgressSnapshot(
        entity_type="recording",
        entity_id=recording_id,
        status=RecordingStatus.PROCESSING.value,
        stage=PreparationStage.QUEUED.value,
        percent=1,
        message="Запись поставлена в очередь на подготовку",
        updated_at=now,
    )


def _job_ratio(job: Mapping[str, object]) -> float:
    status = str(job.get("status") or "pending")

    if status == "succeeded":
        return 1.0
    if status in {"failed", "cancelled"}:
        return 1.0

    completed = job.get("completed")
    total = job.get("total")

    if isinstance(completed, int) and isinstance(total, int) and total > 0:
        return min(0.99, max(0.0, completed / total))

    if status == "running":
        return 0.05

    return 0.0


def _aggregate_subtasks(media_jobs: Sequence[Mapping[str, object]]) -> dict[str, SubtaskProgress]:
    grouped: dict[str, list[Mapping[str, object]]] = {}

    for job in media_jobs:
        operation = str(job.get("operation") or "processing")
        grouped.setdefault(operation, []).append(job)

    subtasks: dict[str, SubtaskProgress] = {}

    for operation, jobs in grouped.items():
        statuses = {str(j.get("status") or "pending") for j in jobs}

        if statuses <= {"succeeded"}:
            agg_status = "completed"

        elif "running" in statuses or ("succeeded" in statuses and len(statuses) > 1):
            agg_status = "running"

        elif statuses & {"failed", "cancelled"}:
            agg_status = "failed"

        else:
            agg_status = "pending"

        totals = [j.get("total") for j in jobs]
        completed = [j.get("completed") for j in jobs]

        if all(isinstance(t, int) for t in totals) and all(isinstance(c, int) for c in completed):
            total_sum = sum(t for t in totals if isinstance(t, int))
            comp_sum = sum(c for c in completed if isinstance(c, int))
            subtasks[operation] = SubtaskProgress(status=agg_status, completed=comp_sum, total=total_sum)

        else:
            done_jobs = sum(1 for j in jobs if j.get("status") == "succeeded")
            subtasks[operation] = SubtaskProgress(status=agg_status, completed=done_jobs, total=len(jobs))

    return subtasks


def build_media_progress_snapshot(
    preparation: RecordingPreparation,
    *,
    now: datetime,
    media_jobs: Sequence[Mapping[str, object]] | None = None,
    message: str | None = None,
) -> ProgressSnapshot:
    jobs = tuple(media_jobs) if media_jobs is not None else preparation.media_jobs
    if not jobs:
        percent = _MEDIA_PERCENT_START
    else:
        avg_ratio = sum(_job_ratio(job) for job in jobs) / len(jobs)
        percent = min(70, _MEDIA_PERCENT_START + round(avg_ratio * _MEDIA_PERCENT_SPAN))

    return ProgressSnapshot(
        entity_type="recording",
        entity_id=preparation.recording_id,
        status=RecordingStatus.PROCESSING.value,
        stage=PreparationStage.PROCESSING_MEDIA.value,
        percent=percent,
        message=message or "Обработка аудио и видео в Media сервисе",
        subtasks=_aggregate_subtasks(jobs),
        updated_at=now,
    )


def stage_recording_progress(
    recording_id: UUID,
    *,
    stage: PreparationStage,
    percent: int,
    message: str,
    now: datetime,
) -> ProgressSnapshot:
    return ProgressSnapshot(
        entity_type="recording",
        entity_id=recording_id,
        status=RecordingStatus.PROCESSING.value,
        stage=stage.value,
        percent=percent,
        message=message,
        updated_at=now,
    )


def terminal_recording_progress(
    recording_id: UUID,
    *,
    status: RecordingStatus,
    message: str,
    now: datetime,
) -> ProgressSnapshot:
    stage = PreparationStage.FAILED if status is RecordingStatus.FAILED else PreparationStage.COMPLETED
    percent = 0 if status is RecordingStatus.FAILED else 100
    return ProgressSnapshot(
        entity_type="recording",
        entity_id=recording_id,
        status=status.value,
        stage=stage.value,
        percent=percent,
        message=message,
        updated_at=now,
    )


__all__ = [
    "build_media_progress_snapshot",
    "initial_recording_progress",
    "progress_room",
    "stage_recording_progress",
    "terminal_recording_progress",
]
