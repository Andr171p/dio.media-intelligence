from typing import Annotated

from uuid import UUID

from ddf.application.dtos import Page, PaginationQuery
from fastapi import APIRouter, Query, status
from fastapi.responses import PlainTextResponse

from src.api.dependencies.auth import CurrentUser, require_auth_user
from src.api.dependencies.recordings import RecordingRepositoryDep
from src.api.dependencies.timeline import SpeakerRevisionRepositoryDep, TimelineRevisionRepositoryDep
from src.application.timeline import (
    TimelineChapterResponse,
    TimelineFilterDTO,
    TimelineItemResponse,
    queries,
)

router = APIRouter(prefix="/recordings", tags=["Timeline"], dependencies=[require_auth_user])

__all__ = ["router"]

TimelineFilterDep = Annotated[TimelineFilterDTO, Query()]


@router.get(
    "/{recording_id}/timeline",
    status_code=status.HTTP_200_OK,
    summary="Получить элементы временной шкалы записи",
)
async def list_recording_timeline(
    user: CurrentUser,
    recording_id: UUID,
    pagination: PaginationQuery,
    filters: TimelineFilterDep,
    recording_repository: RecordingRepositoryDep,
    timeline_repository: TimelineRevisionRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
) -> Page[TimelineItemResponse]:
    return await queries.list_recording_timeline(
        user,
        recording_id,
        pagination,
        filters=filters,
        recording_repository=recording_repository,
        timeline_repository=timeline_repository,
        speaker_repository=speaker_repository,
    )


@router.get(
    "/{recording_id}/chapters.vtt",
    status_code=status.HTTP_200_OK,
    response_class=PlainTextResponse,
    summary="Экспортировать оглавление глав в WebVTT для видеоплеера",
)
async def export_recording_chapters_vtt(
    user: CurrentUser,
    recording_id: UUID,
    recording_repository: RecordingRepositoryDep,
    timeline_repository: TimelineRevisionRepositoryDep,
) -> PlainTextResponse:
    content = await queries.export_recording_chapters_vtt(
        user,
        recording_id,
        recording_repository=recording_repository,
        timeline_repository=timeline_repository,
    )
    return PlainTextResponse(content=content, media_type="text/vtt; charset=utf-8")


@router.get(
    "/{recording_id}/chapters",
    status_code=status.HTTP_200_OK,
    summary="Получить смысловые главы записи",
)
async def list_recording_chapters(
    user: CurrentUser,
    recording_id: UUID,
    recording_repository: RecordingRepositoryDep,
    timeline_repository: TimelineRevisionRepositoryDep,
) -> tuple[TimelineChapterResponse, ...]:
    return await queries.list_recording_chapters(
        user,
        recording_id,
        recording_repository=recording_repository,
        timeline_repository=timeline_repository,
    )
