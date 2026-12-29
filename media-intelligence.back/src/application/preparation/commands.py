from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from ddf.application.dsl import Condition, Group
from ddf.application.dtos import OffsetPagination, Sort
from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork
from ddf.domain.utils import apply_changes

from src.application.auth import AuthUser
from src.application.common.events import persist_domain_events
from src.application.progress import (
    build_media_progress_snapshot,
    initial_recording_progress,
    progress_tracker,
)
from src.application.recordings import RecordingPreparationRepository, RecordingRepository, access
from src.domain.recordings import PreparationStatus, RecordingPreparation, RecordingStatus

from .builders import build_recording_preparation_response, format_media_job_progress_message
from .coordinator import MediaJobSettledDTO, MediaJobTerminalStatus, preparation_coordinator
from .dtos import (
    MediaJobLifecycleDTO,
    MediaJobProgressedDTO,
    RecordingPreparationResponse,
    RequestPreparationDTO,
)


def _patch_media_jobs(
    media_jobs: tuple[Mapping[str, object], ...],
    job_id: UUID,
    **updates: object,
) -> tuple[dict[str, object], ...]:
    target = str(job_id)
    non_null_updates = {k: v for k, v in updates.items() if v is not None}
    return tuple(
        {**job, **non_null_updates} if str(job.get("job_id")) == target else dict(job) for job in media_jobs
    )


async def request_preparation(
    auth: AuthUser,
    recording_id: UUID,
    dto: RequestPreparationDTO,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> RecordingPreparationResponse:
    """Запускает подготовку записи или возвращает уже готовую ревизию того же уровня ``effort``."""

    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )

    now = datetime.now(UTC)
    effort = dto.effort or recording.effort

    if (
        not dto.force
        and recording.status is RecordingStatus.READY
        and recording.active_preparation_id is None
        and recording.current_timeline_revision_id is not None
        and recording.effort == effort
    ):
        existing = await preparation_repository.find(
            OffsetPagination(page=1, size=1),
            query=Group(
                op="$and",
                filters=(
                    Condition(field="recordingId", op="$eq", value=recording.id),
                    Condition(field="timelineRevisionId", op="$eq", value=recording.current_timeline_revision_id),
                    Condition(field="effort", op="$eq", value=effort.value),
                    Condition(field="status", op="$eq", value=PreparationStatus.SUCCEEDED.value),
                ),
            ),
            sort=Sort(field="createdAt", direction="desc"),
        )
        if existing.items:
            await uow.commit()
            return build_recording_preparation_response(existing.items[0])

    preparation = RecordingPreparation(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        effort=effort,
        created_at=now,
        updated_at=now,
    )
    recording.start_preparation(preparation_id=preparation.id, effort=effort, now=now)

    await preparation_repository.create(preparation)
    await recording_repository.update(recording)
    await persist_domain_events(recording, event_store=event_store, outbox=outbox)
    await uow.commit()

    snapshot = initial_recording_progress(recording.id, now=now)
    await progress_tracker.publish(snapshot)

    return build_recording_preparation_response(preparation, progress=snapshot)


async def report_media_job_progress(
    dto: MediaJobProgressedDTO,
    *,
    preparation_repository: RecordingPreparationRepository,
) -> None:
    """Обновляет горячий снимок прогресса по эфемерному событию ``dio.media.srv`` без записи в БД."""

    if (preparation := await preparation_repository.find_by_media_job_id(dto.job_id)) is None:
        return

    if preparation.status.is_terminal:
        return

    updated_jobs = _patch_media_jobs(
        preparation.media_jobs,
        dto.job_id,
        status="running",
        phase=dto.phase,
        completed=dto.completed,
        total=dto.total,
    )
    snapshot = build_media_progress_snapshot(
        preparation,
        now=datetime.now(UTC),
        media_jobs=updated_jobs,
        message=format_media_job_progress_message(dto),
    )
    await progress_tracker.publish(snapshot)


async def mark_media_job_started(
    dto: MediaJobLifecycleDTO,
    *,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> None:
    preparation = await preparation_repository.find_by_media_job_id(dto.job_id, for_update=True)
    if preparation is None or preparation.status.is_terminal:
        return

    updated_jobs = _patch_media_jobs(preparation.media_jobs, dto.job_id, status="running")
    apply_changes(preparation, media_jobs=updated_jobs)

    await preparation_repository.update(preparation)
    await uow.commit()

    snapshot = build_media_progress_snapshot(preparation, now=datetime.now(UTC))
    await progress_tracker.publish(snapshot)


async def finish_media_job(
    dto: MediaJobLifecycleDTO,
    *,
    status: MediaJobTerminalStatus,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> None:
    if (preparation := await preparation_repository.find_by_media_job_id(dto.job_id, for_update=True)) is None:
        return

    if not preparation.status.is_terminal:
        updated_jobs = _patch_media_jobs(
            preparation.media_jobs,
            dto.job_id,
            status=status,
            failure_code=dto.failure_code,
        )
        apply_changes(preparation, media_jobs=updated_jobs)
        await preparation_repository.update(preparation)
        await uow.commit()

        snapshot = build_media_progress_snapshot(preparation, now=datetime.now(UTC))
        await progress_tracker.publish(snapshot)

    await preparation_coordinator.on_media_job_settled(
        preparation.id,
        MediaJobSettledDTO(
            job_id=dto.job_id,
            asset_id=dto.asset_id,
            operation=dto.operation,
            status=status,
            failure_code=dto.failure_code,
        ),
    )


__all__ = [
    "finish_media_job",
    "mark_media_job_started",
    "report_media_job_progress",
    "request_preparation",
]
