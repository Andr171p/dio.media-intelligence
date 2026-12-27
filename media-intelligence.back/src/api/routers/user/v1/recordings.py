"""Пользовательский API логических записей."""

from typing import Annotated

from uuid import UUID

from ddf.infra.outbox.sqlalchemy import SqlAlchemyOutboxStore
from fastapi import APIRouter, Query, status

from src.api.dependencies.auth import CurrentUser
from src.api.dependencies.db import DBSession, OutboxDep, sessionmaker
from src.api.dependencies.media import media_client
from src.api.dependencies.recordings import RecordingRepositoryDep
from src.api.dependencies.temporal import get_preparation_starter
from src.api.dependencies.timeline import TimelineRevisionRepositoryDep
from src.application.preparation import StartPreparationDTO
from src.application.preparation import commands as preparation_commands
from src.application.preparation.exceptions import PreparationTemporalUnavailableError
from src.application.recordings import AttachSourceDTO, CreateRecordingDTO, RecordingResponse, commands, queries
from src.application.timeline import TimelineWindowResponse
from src.application.timeline import queries as timeline_queries
from src.infra.database.repositories import SqlAlchemyRecordingRepository, SqlAlchemyTimelineRevisionRepository
from src.infra.outbox import OUTBOX_CHANNEL

router = APIRouter(prefix="/recordings", tags=["Recordings"])


@router.post("", status_code=status.HTTP_201_CREATED, summary="Создать запись")
async def create_recording(
    dto: CreateRecordingDTO,
    auth: CurrentUser,
    recording_repository: RecordingRepositoryDep,
    outbox: OutboxDep,
    db: DBSession,
) -> RecordingResponse:
    recording = await commands.create_recording(
        auth,
        dto,
        recording_repository=recording_repository,
        outbox=outbox,
        uow=db,
    )
    return RecordingResponse.model_validate(recording)


@router.get("/{recording_id}", status_code=status.HTTP_200_OK, summary="Получить запись")
async def get_recording(
    recording_id: UUID,
    auth: CurrentUser,
    recording_repository: RecordingRepositoryDep,
) -> RecordingResponse:
    recording = await queries.get_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    return RecordingResponse.model_validate(recording)


@router.post(
    "/{recording_id}/sources",
    status_code=status.HTTP_200_OK,
    summary="Прикрепить источник записи",
)
async def attach_source(
    recording_id: UUID,
    dto: AttachSourceDTO,
    auth: CurrentUser,
    recording_repository: RecordingRepositoryDep,
    outbox: OutboxDep,
    db: DBSession,
) -> RecordingResponse:
    recording = await commands.attach_source(
        auth,
        recording_id,
        dto,
        recording_repository=recording_repository,
        media_asset_repository=media_client,
        outbox=outbox,
        uow=db,
    )
    return RecordingResponse.model_validate(recording)


@router.post(
    "/{recording_id}/preparations",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Запустить подготовку записи",
)
async def start_preparation(
    recording_id: UUID,
    auth: CurrentUser,
    recording_repository: RecordingRepositoryDep,
    outbox: OutboxDep,
    db: DBSession,
    dto: StartPreparationDTO | None = None,
) -> RecordingResponse:
    starter = await get_preparation_starter()
    recording = await preparation_commands.start_preparation(
        auth,
        recording_id,
        dto or StartPreparationDTO(),
        recording_repository=recording_repository,
        outbox=outbox,
        uow=db,
    )
    workflow_id = f"preparation:{recording.id}:{recording.version}"
    try:
        await starter.start_preparation(recording.id, workflow_id=workflow_id)
    except Exception as exc:
        async with sessionmaker() as session:
            await preparation_commands.fail_preparation_run(
                recording.id,
                recording_repository=SqlAlchemyRecordingRepository(session),
                timeline_revision_repository=SqlAlchemyTimelineRevisionRepository(session),
                outbox=SqlAlchemyOutboxStore(session, notify_channel=OUTBOX_CHANNEL),
                uow=session,
                reason="temporal_start_failed",
            )
        if isinstance(exc, PreparationTemporalUnavailableError):
            raise
        raise PreparationTemporalUnavailableError() from exc

    return RecordingResponse.model_validate(recording)


@router.get(
    "/{recording_id}/timeline",
    status_code=status.HTTP_200_OK,
    summary="Получить окно Timeline записи",
)
async def get_timeline(
    recording_id: UUID,
    auth: CurrentUser,
    recording_repository: RecordingRepositoryDep,
    timeline_revision_repository: TimelineRevisionRepositoryDep,
    from_ms: Annotated[int | None, Query(alias="fromMs", ge=0)] = None,
    to_ms: Annotated[int | None, Query(alias="toMs", ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=2000)] = 500,
) -> TimelineWindowResponse:
    return await timeline_queries.get_timeline_window(
        auth,
        recording_id,
        from_ms=from_ms,
        to_ms=to_ms,
        limit=limit,
        recording_repository=recording_repository,
        timeline_revision_repository=timeline_revision_repository,
    )
