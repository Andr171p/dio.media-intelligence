"""Пользовательский API логических записей."""

from uuid import UUID

from fastapi import APIRouter, status

from src.api.dependencies.auth import CurrentUser
from src.api.dependencies.db import DBSession, OutboxDep
from src.api.dependencies.media import media_client
from src.api.dependencies.recordings import RecordingRepositoryDep
from src.application.recordings import AttachSourceDTO, CreateRecordingDTO, RecordingResponse, commands, queries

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
