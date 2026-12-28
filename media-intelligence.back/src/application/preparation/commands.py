from datetime import UTC, datetime
from uuid import UUID

from ddf.application.dsl import Condition, Group
from ddf.application.dtos import OffsetPagination, Sort
from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork

from src.application.auth import AuthUser
from src.application.common.events import persist_domain_events
from src.application.progress import initial_recording_progress, progress_tracker
from src.application.recordings import RecordingPreparationRepository, RecordingRepository, access
from src.domain.recordings import PreparationStatus, RecordingPreparation, RecordingStatus

from .builders import build_recording_preparation_response
from .dtos import RecordingPreparationResponse, RequestPreparationDTO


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
            return build_recording_preparation_response(existing.items[0], progress=...)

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


__all__ = ["request_preparation"]
