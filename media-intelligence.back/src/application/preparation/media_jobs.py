from datetime import UTC, datetime
from operator import attrgetter

from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found
from ddf.domain.utils import apply_changes

from src.application.media import media_client
from src.application.progress import build_media_progress_snapshot, progress_tracker
from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.domain.recordings import (
    PreparationStage,
    PreparationStatus,
    Recording,
    RecordingPreparation,
)

from .dtos import MediaJobStateDTO, PreparationTargetDTO
from .planner import plan_source_job


async def start_media_jobs(
    target: PreparationTargetDTO,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> tuple[MediaJobStateDTO, ...]:
    """Идемпотентно создаёт задачи обработки в ``dio.media.srv`` для всех источников записи."""

    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        target.preparation_id,
        RecordingPreparation,
    )
    existing_states = tuple(MediaJobStateDTO.model_validate(job) for job in preparation.media_jobs)
    if preparation.status.is_terminal:
        return existing_states

    recording = await get_or_raise_not_found(recording_repository.read, target.recording_id, Recording)
    now = datetime.now(UTC)

    if preparation.status is PreparationStatus.PENDING:
        preparation.start(now=now)

    existing_by_source = {state.source_id: state for state in existing_states}
    dispatched: list[MediaJobStateDTO] = []

    for source in sorted(recording.sources, key=attrgetter("position")):
        if (already_created := existing_by_source.get(source.id)) is not None:
            dispatched.append(already_created)
            continue

        operation, params = plan_source_job(source, effort=preparation.effort, language=recording.language)
        created_job = await media_client.create_processing_job(source.asset_id, operation=operation, params=params)
        dispatched.append(
            MediaJobStateDTO(
                job_id=created_job.id,
                asset_id=source.asset_id,
                source_id=source.id,
                operation=operation,
                status=created_job.status,
                failure_code=created_job.failure_code,
            ),
        )

    serialized_jobs = tuple(state.model_dump(mode="json", exclude_none=True) for state in dispatched)
    apply_changes(preparation, stage=PreparationStage.PROCESSING_MEDIA, media_jobs=serialized_jobs)
    await preparation_repository.update(preparation)
    await uow.commit()

    await progress_tracker.publish(build_media_progress_snapshot(preparation, now=now))
    return tuple(dispatched)


async def reconcile_media_jobs(
    target: PreparationTargetDTO,
    *,
    preparation_repository: RecordingPreparationRepository,
    uow: UnitOfWork,
) -> tuple[MediaJobStateDTO, ...]:
    """Страховочный опрос ``dio.media.srv`` на случай потери сообщения брокером или гонки при старте."""

    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        target.preparation_id,
        RecordingPreparation,
    )
    current_states = tuple(MediaJobStateDTO.model_validate(entry) for entry in preparation.media_jobs)
    if preparation.status.is_terminal:
        return current_states

    changed = False
    reconciled: list[MediaJobStateDTO] = []

    for state in current_states:
        if state.is_terminal:
            reconciled.append(state)
            continue

        remote_job = await media_client.get_processing_job(state.asset_id, state.job_id)
        if remote_job.status != state.status or remote_job.failure_code != state.failure_code:
            updated_state = state.model_copy(
                update={
                    "status": remote_job.status,
                    "failure_code": remote_job.failure_code,
                },
            )
            changed = True
            reconciled.append(updated_state)
        else:
            reconciled.append(state)

    if changed:
        now = datetime.now(UTC)
        serialized_jobs = tuple(state.model_dump(mode="json", exclude_none=True) for state in reconciled)
        apply_changes(preparation, media_jobs=serialized_jobs)
        await preparation_repository.update(preparation)
        await uow.commit()
        await progress_tracker.publish(build_media_progress_snapshot(preparation, now=now))

    return tuple(reconciled)


__all__ = ["reconcile_media_jobs", "start_media_jobs"]
