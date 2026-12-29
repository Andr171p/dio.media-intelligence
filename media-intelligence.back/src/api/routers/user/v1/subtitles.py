from typing import Annotated

from uuid import UUID

from fastapi import APIRouter, Query, status
from fastapi.responses import PlainTextResponse

from src.api.dependencies.auth import CurrentUser, require_auth_user
from src.api.dependencies.recordings import RecordingRepositoryDep
from src.api.dependencies.subtitles import SubtitleTrackRepositoryDep
from src.api.dependencies.timeline import SpeakerRevisionRepositoryDep
from src.application.subtitles import (
    SubtitleExportQueryDTO,
    SubtitleTrackDetailResponse,
    SubtitleTrackQueryDTO,
    SubtitleTrackResponse,
    queries,
)

router = APIRouter(prefix="/recordings", tags=["Subtitles"], dependencies=[require_auth_user])

__all__ = ["router"]

SubtitleTrackQueryDep = Annotated[SubtitleTrackQueryDTO, Query()]
SubtitleExportQueryDep = Annotated[SubtitleExportQueryDTO, Query()]


@router.get(
    "/{recording_id}/subtitles",
    status_code=status.HTTP_200_OK,
    summary="Получить список дорожек субтитров записи",
)
async def list_recording_subtitles(
    user: CurrentUser,
    recording_id: UUID,
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
) -> tuple[SubtitleTrackResponse, ...]:
    return await queries.list_recording_subtitle_tracks(
        user,
        recording_id,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
    )


@router.get(
    "/{recording_id}/subtitles/{track_id}.vtt",
    status_code=status.HTTP_200_OK,
    response_class=PlainTextResponse,
    summary="Экспортировать дорожку субтитров в WebVTT",
)
async def export_recording_subtitles_vtt(
    user: CurrentUser,
    recording_id: UUID,
    track_id: UUID,
    options: SubtitleExportQueryDep,
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
) -> PlainTextResponse:
    content = await queries.export_recording_subtitles(
        user,
        recording_id,
        track_id,
        fmt="vtt",
        options=options,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
    return PlainTextResponse(content=content, media_type="text/vtt; charset=utf-8")


@router.get(
    "/{recording_id}/subtitles/{track_id}.srt",
    status_code=status.HTTP_200_OK,
    response_class=PlainTextResponse,
    summary="Экспортировать дорожку субтитров в SubRip (SRT)",
)
async def export_recording_subtitles_srt(
    user: CurrentUser,
    recording_id: UUID,
    track_id: UUID,
    options: SubtitleExportQueryDep,
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
) -> PlainTextResponse:
    content = await queries.export_recording_subtitles(
        user,
        recording_id,
        track_id,
        fmt="srt",
        options=options,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
    return PlainTextResponse(content=content, media_type="application/x-subrip; charset=utf-8")


@router.get(
    "/{recording_id}/subtitles/{track_id}",
    status_code=status.HTTP_200_OK,
    summary="Получить титры дорожки субтитров в JSON",
)
async def get_recording_subtitle_track(
    user: CurrentUser,
    recording_id: UUID,
    track_id: UUID,
    options: SubtitleTrackQueryDep,
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
) -> SubtitleTrackDetailResponse:
    return await queries.get_recording_subtitle_track(
        user,
        recording_id,
        track_id,
        options=options,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
