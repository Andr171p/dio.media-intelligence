"""Activities оркестрации подготовки: снимок, Media jobs, импорт Timeline и спикеры."""

import asyncio
from uuid import UUID

from temporalio import activity
from temporalio.exceptions import ApplicationError

from src.application.preparation import commands as preparation_commands
from src.application.preparation.dtos import PreparationPlan, PreparationPollResult
from src.application.preparation.exceptions import PreparationFailedError, UnsupportedPreparationSourceError
from src.application.speakers import commands as speaker_commands
from src.application.timeline import commands as timeline_commands
from src.application.timeline.exceptions import TimelineImportError
from src.infra.temporal.runtime import (
    binding_repository,
    cluster_repository,
    get_runtime,
    mention_repository,
    outbox_store,
    participant_repository,
    recording_repository,
    session_scope,
    speaker_revision_repository,
    timeline_repository,
)

_NON_RETRYABLE = (
    PreparationFailedError,
    UnsupportedPreparationSourceError,
    TimelineImportError,
)


def _reraise(error: Exception) -> None:
    if isinstance(error, _NON_RETRYABLE):
        raise ApplicationError(str(error), type=type(error).__name__, non_retryable=True) from error
    raise error


@activity.defn
async def inspect_preparation(recording_id: UUID) -> dict[str, object]:
    async with session_scope() as session:
        return await preparation_commands.inspect_preparation(
            recording_id,
            recording_repository=recording_repository(session),
        )


@activity.defn
async def mark_preparation_stage(recording_id: UUID, stage: str) -> None:
    async with session_scope() as session:
        await preparation_commands.mark_preparation_stage(
            recording_id,
            stage=stage,
            recording_repository=recording_repository(session),
            uow=session,
        )


@activity.defn
async def load_preparation_plan(recording_id: UUID) -> PreparationPlan:
    try:
        async with session_scope() as session:
            return await preparation_commands.load_preparation_plan(
                recording_id,
                recording_repository=recording_repository(session),
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def ensure_source_processing_job(recording_id: UUID, source_id: UUID) -> PreparationPollResult:
    runtime = get_runtime()
    try:
        async with session_scope() as session:
            return await preparation_commands.ensure_source_processing_job(
                recording_id,
                source_id,
                recording_repository=recording_repository(session),
                media_asset_repository=runtime.media_client,
                media_processing_repository=runtime.media_client,
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def poll_source_processing_job(recording_id: UUID, source_id: UUID) -> PreparationPollResult:
    runtime = get_runtime()
    try:
        async with session_scope() as session:
            return await preparation_commands.poll_source_processing_job(
                recording_id,
                source_id,
                recording_repository=recording_repository(session),
                media_processing_repository=runtime.media_client,
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def apply_source_job_result(recording_id: UUID, source_id: UUID) -> None:
    runtime = get_runtime()
    try:
        async with session_scope() as session:
            await preparation_commands.apply_source_job_result(
                recording_id,
                source_id,
                recording_repository=recording_repository(session),
                media_processing_repository=runtime.media_client,
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def begin_timeline_import(recording_id: UUID) -> UUID:
    try:
        async with session_scope() as session:
            return await timeline_commands.begin_timeline_import(
                recording_id,
                recording_repository=recording_repository(session),
                timeline_revision_repository=timeline_repository(session),
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def import_source_artifacts(recording_id: UUID, source_id: UUID) -> None:
    runtime = get_runtime()

    async def _heartbeat() -> None:
        while True:
            activity.heartbeat("import")
            await asyncio.sleep(20)

    heartbeat_task = asyncio.create_task(_heartbeat())
    try:
        async with session_scope() as session:
            await timeline_commands.import_source_artifacts(
                recording_id,
                source_id,
                recording_repository=recording_repository(session),
                timeline_revision_repository=timeline_repository(session),
                media_processing_repository=runtime.media_client,
                media_asset_repository=runtime.media_client,
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise
    finally:
        heartbeat_task.cancel()


@activity.defn
async def publish_timeline_revision(recording_id: UUID) -> UUID:
    try:
        async with session_scope() as session:
            return await timeline_commands.publish_timeline_revision(
                recording_id,
                recording_repository=recording_repository(session),
                timeline_revision_repository=timeline_repository(session),
                outbox=outbox_store(session),
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def resolve_speakers(recording_id: UUID) -> UUID:
    try:
        async with session_scope() as session:
            return await speaker_commands.resolve_speakers(
                recording_id,
                recording_repository=recording_repository(session),
                timeline_revision_repository=timeline_repository(session),
                speaker_revision_repository=speaker_revision_repository(session),
                participant_repository=participant_repository(session),
                mention_repository=mention_repository(session),
                cluster_repository=cluster_repository(session),
                binding_repository=binding_repository(session),
                outbox=outbox_store(session),
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def complete_preparation_run(recording_id: UUID) -> None:
    try:
        async with session_scope() as session:
            await preparation_commands.complete_preparation_run(
                recording_id,
                recording_repository=recording_repository(session),
                outbox=outbox_store(session),
                uow=session,
            )
    except Exception as error:
        _reraise(error)
        raise


@activity.defn
async def fail_preparation_run(recording_id: UUID, reason: str) -> None:
    async with session_scope() as session:
        await preparation_commands.fail_preparation_run(
            recording_id,
            recording_repository=recording_repository(session),
            timeline_revision_repository=timeline_repository(session),
            outbox=outbox_store(session),
            uow=session,
            reason=reason,
        )
