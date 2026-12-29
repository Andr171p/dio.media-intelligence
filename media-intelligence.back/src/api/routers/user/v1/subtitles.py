from typing import Annotated

from uuid import UUID

from fastapi import APIRouter, Query, status
from fastapi.responses import PlainTextResponse

from src.api.dependencies.auth import CurrentUser, require_auth_user
from src.api.dependencies.recordings import RecordingRepositoryDep
from src.api.dependencies.subtitles import SubtitleTrackRepositoryDep
from src.api.dependencies.timeline import SpeakerRevisionRepositoryDep
from src.application.subtitles import SubtitleTrackDetailResponse, SubtitleTrackResponse, queries

router = APIRouter(prefix="/recordings", tags=["Subtitles"], dependencies=[require_auth_user])

__all__ = ["router"]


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
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
    include_speakers: Annotated[
        bool,
        Query(alias="includeSpeakers", description="Включать теги спикеров <v Имя>"),
    ] = True,
    source_id: Annotated[
        UUID | None,
        Query(alias="sourceId", description="Сдвинуть таймкоды под конкретный медиа-источник"),
    ] = None,
) -> PlainTextResponse:
    content = await queries.export_recording_subtitles(
        user,
        recording_id,
        track_id,
        fmt="vtt",
        include_speakers=include_speakers,
        source_id=source_id,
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
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
    include_speakers: Annotated[
        bool,
        Query(alias="includeSpeakers", description="Добавлять префикс [Имя] при смене спикера"),
    ] = True,
    source_id: Annotated[
        UUID | None,
        Query(alias="sourceId", description="Сдвинуть таймкоды под конкретный медиа-источник"),
    ] = None,
) -> PlainTextResponse:
    content = await queries.export_recording_subtitles(
        user,
        recording_id,
        track_id,
        fmt="srt",
        include_speakers=include_speakers,
        source_id=source_id,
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
    recording_repository: RecordingRepositoryDep,
    subtitle_repository: SubtitleTrackRepositoryDep,
    speaker_repository: SpeakerRevisionRepositoryDep,
    source_id: Annotated[
        UUID | None,
        Query(alias="sourceId", description="Отфильтровать и сдвинуть титры под конкретный источник"),
    ] = None,
) -> SubtitleTrackDetailResponse:
    return await queries.get_recording_subtitle_track(
        user,
        recording_id,
        track_id,
        source_id=source_id,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
