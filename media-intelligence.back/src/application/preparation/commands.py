from datetime import UTC, datetime
from uuid import UUID

from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork

from src.application.auth import AuthUser
from src.application.common.events import persist_domain_events
from src.application.progress.tracker import progress_tracker
from src.application.recordings import RecordingPreparationRepository, RecordingRepository, access
from src.domain.recordings import RecordingPreparation

from .dtos import RequestPreparationDTO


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
) -> RecordingPreparation:  # Нужно ли тут проверить, что уже нет готовой подготовки с такими же fingerprints?
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )

    now = datetime.now(UTC)
    effort = dto.effort or recording.effort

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

    await progress_tracker.publish(initial_recording_progress(recording.id, now=now))
    return preparation
