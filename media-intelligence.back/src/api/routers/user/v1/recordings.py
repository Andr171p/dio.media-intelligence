from typing import Annotated

from uuid import UUID

from ddf.application.dtos import CursorPagination, Page, PaginationQuery
from ddf.application.events import StoredEvent
from fastapi import APIRouter, Depends, Query, status

from src.api.dependencies.auth import CurrentUser, require_auth_user
from src.api.dependencies.db import DBSession, EventStoreDep, OutboxDep
from src.api.dependencies.recordings import PreparationRepositoryDep, RecordingRepositoryDep
from src.application.preparation import RecordingPreparationResponse, RequestPreparationDTO
from src.application.preparation import commands as preparation
from src.application.recordings import (
    AttachSourceInputDTO,
    CreateRecordingDTO,
    RecordingDetailDTO,
    RecordingFilterDTO,
    RecordingSourceResponse,
    RecordingSummaryDTO,
    UpdateRecordingDTO,
    commands,
    queries,
)

router = APIRouter(prefix="/recordings", tags=["Recordings"], dependencies=[require_auth_user])

__all__ = ["router"]

RecordingFilterDep = Annotated[RecordingFilterDTO, Query()]


def _get_cursor_pagination(
    size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query()] = None,
) -> CursorPagination:
    return CursorPagination(cursor=cursor, size=size)


CursorPaginationDep = Annotated[CursorPagination, Depends(_get_cursor_pagination)]


@router.post("", status_code=status.HTTP_201_CREATED, summary="Создать запись")
async def create_recording(
    auth: CurrentUser,
    dto: CreateRecordingDTO,
    recording_repository: RecordingRepositoryDep,
    event_store: EventStoreDep,
    outbox: OutboxDep,
    db: DBSession,
) -> RecordingDetailDTO:
    return await commands.create_recording(
        auth,
        dto,
        recording_repository=recording_repository,
        event_store=event_store,
        outbox=outbox,
        uow=db,
    )


@router.get("", status_code=status.HTTP_200_OK, summary="Получить список записей")
async def list_recordings(
    user: CurrentUser,
    pagination: PaginationQuery,
    filters: RecordingFilterDep,
    recording_repository: RecordingRepositoryDep,
) -> Page[RecordingSummaryDTO]:
    return await queries.list_recordings(
        user,
        pagination,
        filters=filters,
        recording_repository=recording_repository,
    )


@router.get("/{recording_id}", status_code=status.HTTP_200_OK, summary="Получить запись")
async def get_recording(
    user: CurrentUser,
    recording_id: UUID,
    recording_repository: RecordingRepositoryDep,
) -> RecordingDetailDTO:
    return await queries.get_recording(user, recording_id, recording_repository=recording_repository)


@router.patch("/{recording_id}", status_code=status.HTTP_200_OK, summary="Обновить запись")
async def update_recording(
    user: CurrentUser,
    recording_id: UUID,
    dto: UpdateRecordingDTO,
    recording_repository: RecordingRepositoryDep,
    db: DBSession,
) -> RecordingDetailDTO:
    return await commands.update_recording(
        user,
        recording_id,
        dto,
        recording_repository=recording_repository,
        uow=db,
    )


@router.post("/{recording_id}/sources", status_code=status.HTTP_201_CREATED, summary="Прикрепить источник к записи")
async def attach_recording_source(
    user: CurrentUser,
    recording_id: UUID,
    dto: AttachSourceInputDTO,
    recording_repository: RecordingRepositoryDep,
    event_store: EventStoreDep,
    outbox: OutboxDep,
    db: DBSession,
) -> RecordingSourceResponse:
    return await commands.attach_recording_source(
        user,
        recording_id,
        dto,
        recording_repository=recording_repository,
        event_store=event_store,
        outbox=outbox,
        uow=db,
    )


@router.post(
    "/{recording_id}/preparations",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Запустить подготовку записи",
)
async def request_preparation(
    user: CurrentUser,
    recording_id: UUID,
    recording_repository: RecordingRepositoryDep,
    preparation_repository: PreparationRepositoryDep,
    event_store: EventStoreDep,
    outbox: OutboxDep,
    db: DBSession,
    dto: RequestPreparationDTO | None = None,
) -> RecordingPreparationResponse:
    return await preparation.request_preparation(
        user,
        recording_id,
        dto or RequestPreparationDTO(),
        recording_repository=recording_repository,
        preparation_repository=preparation_repository,
        event_store=event_store,
        outbox=outbox,
        uow=db,
    )


@router.get("/{recording_id}/events", status_code=status.HTTP_200_OK, summary="Получить историю событий записи")
async def list_recording_events(
    user: CurrentUser,
    recording_id: UUID,
    pagination: CursorPaginationDep,
    recording_repository: RecordingRepositoryDep,
    event_store: EventStoreDep,
) -> Page[StoredEvent]:
    return await queries.list_recording_events(
        user,
        recording_id,
        pagination,
        recording_repository=recording_repository,
        event_store=event_store,
    )
