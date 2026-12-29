from typing import Annotated

from fastapi import Depends

from src.application.participants import SpeakerRevisionRepository
from src.application.timeline import TimelineRevisionRepository
from src.infra.database.repositories import (
    SqlAlchemySpeakerRevisionRepository,
    SqlAlchemyTimelineRevisionRepository,
)

from .db import DBSession


def get_timeline_revision_repository(session: DBSession) -> TimelineRevisionRepository:
    return SqlAlchemyTimelineRevisionRepository(session)


def get_speaker_revision_repository(session: DBSession) -> SpeakerRevisionRepository:
    return SqlAlchemySpeakerRevisionRepository(session)


TimelineRevisionRepositoryDep = Annotated[
    TimelineRevisionRepository,
    Depends(get_timeline_revision_repository),
]
SpeakerRevisionRepositoryDep = Annotated[
    SpeakerRevisionRepository,
    Depends(get_speaker_revision_repository),
]

__all__ = [
    "SpeakerRevisionRepositoryDep",
    "TimelineRevisionRepositoryDep",
    "get_speaker_revision_repository",
    "get_timeline_revision_repository",
]
