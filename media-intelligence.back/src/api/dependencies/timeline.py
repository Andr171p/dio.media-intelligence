from typing import Annotated

from fastapi import Depends

from src.api.dependencies.db import DBSession
from src.application.timeline import TimelineRevisionRepository
from src.infra.database.repositories import SqlAlchemyTimelineRevisionRepository


def get_timeline_revision_repository(session: DBSession) -> TimelineRevisionRepository:
    return SqlAlchemyTimelineRevisionRepository(session)


TimelineRevisionRepositoryDep = Annotated[TimelineRevisionRepository, Depends(get_timeline_revision_repository)]

__all__ = ["TimelineRevisionRepositoryDep"]
