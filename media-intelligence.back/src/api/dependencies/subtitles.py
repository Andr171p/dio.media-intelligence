from typing import Annotated

from fastapi import Depends

from src.application.subtitles import SubtitleTrackRepository
from src.infra.database.repositories import SqlAlchemySubtitleTrackRepository

from .db import DBSession


def get_subtitle_track_repository(session: DBSession) -> SubtitleTrackRepository:
    return SqlAlchemySubtitleTrackRepository(session)


SubtitleTrackRepositoryDep = Annotated[
    SubtitleTrackRepository,
    Depends(get_subtitle_track_repository),
]

__all__ = ["SubtitleTrackRepositoryDep", "get_subtitle_track_repository"]
