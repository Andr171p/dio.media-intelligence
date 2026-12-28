from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitRouter

from src.application.preparation import MediaJobLifecycleDTO, MediaJobProgressedDTO, commands
from src.consumers.dependencies import DBSession, PreparationRepositoryDep
from src.consumers.envelopes import IncomingEnvelope
from src.consumers.topology import (
    DIOS_EVENTS_EXCHANGE,
    MEDIA_JOB_CANCELLED_QUEUE,
    MEDIA_JOB_FAILED_QUEUE,
    MEDIA_JOB_PROGRESSED_QUEUE,
    MEDIA_JOB_STARTED_QUEUE,
    MEDIA_JOB_SUCCEEDED_QUEUE,
)

router = RabbitRouter()


@router.subscriber( MEDIA_JOB_PROGRESSED_QUEUE, DIOS_EVENTS_EXCHANGE, ack_policy=AckPolicy.ACK_FIRST)
async def on_media_job_progressed(
    envelope: IncomingEnvelope[MediaJobProgressedDTO],
    preparation_repository: PreparationRepositoryDep,
) -> None:
    await commands.report_media_job_progress(
        envelope.payload,
        preparation_repository=preparation_repository,
    )


@router.subscriber(MEDIA_JOB_STARTED_QUEUE, DIOS_EVENTS_EXCHANGE)
async def on_media_job_started(
    envelope: IncomingEnvelope[MediaJobLifecycleDTO],
    preparation_repository: PreparationRepositoryDep,
    db: DBSession,
) -> None:
    await commands.mark_media_job_started(
        envelope.payload,
        preparation_repository=preparation_repository,
        uow=db,
    )


@router.subscriber(MEDIA_JOB_SUCCEEDED_QUEUE, DIOS_EVENTS_EXCHANGE)
async def on_media_job_succeeded(
    envelope: IncomingEnvelope[MediaJobLifecycleDTO],
    preparation_repository: PreparationRepositoryDep,
    db: DBSession,
) -> None:
    await commands.finish_media_job(
        envelope.payload,
        status="succeeded",
        preparation_repository=preparation_repository,
        uow=db,
    )


@router.subscriber(MEDIA_JOB_FAILED_QUEUE, DIOS_EVENTS_EXCHANGE)
async def on_media_job_failed(
    envelope: IncomingEnvelope[MediaJobLifecycleDTO],
    preparation_repository: PreparationRepositoryDep,
    db: DBSession,
) -> None:
    await commands.finish_media_job(
        envelope.payload,
        status="failed",
        preparation_repository=preparation_repository,
        uow=db,
    )


@router.subscriber(MEDIA_JOB_CANCELLED_QUEUE, DIOS_EVENTS_EXCHANGE)
async def on_media_job_cancelled(
    envelope: IncomingEnvelope[MediaJobLifecycleDTO],
    preparation_repository: PreparationRepositoryDep,
    db: DBSession,
) -> None:
    await commands.finish_media_job(
        envelope.payload,
        status="cancelled",
        preparation_repository=preparation_repository,
        uow=db,
    )


__all__ = ["router"]
