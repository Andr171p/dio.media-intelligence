from collections.abc import Awaitable, Callable, Mapping
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.application.auth import AuthUser
from src.infra.database.repositories import (
    SqlAlchemyAnalysisRunRepository,
    SqlAlchemyRecordingRepository,
    SqlAlchemySubtitleTrackRepository,
)

type AccessRule = Callable[[AsyncSession, AuthUser, UUID], Awaitable[bool]]

_ACCESS_RULES: dict[str, AccessRule] = {}


def access_rule(entity_type: str) -> Callable[[AccessRule], AccessRule]:
    def decorator(rule: AccessRule) -> AccessRule:
        _ACCESS_RULES[entity_type] = rule
        return rule
    return decorator


def get_access_rule(entity_type: str) -> AccessRule | None:
    return _ACCESS_RULES.get(entity_type)


@access_rule("recording")
async def _can_access_recording(session: AsyncSession, user: AuthUser, entity_id: UUID) -> bool:
    repository = SqlAlchemyRecordingRepository(session)
    return (recording := await repository.read(entity_id)) is not None and recording.created_by == user.id


@access_rule("subtitles")
async def _can_access_subtitles(session: AsyncSession, user: AuthUser, entity_id: UUID) -> bool:
    if (track := await SqlAlchemySubtitleTrackRepository(session).read(entity_id)) is None:
        return False
    return await _can_access_recording(session, user, track.recording_id)


@access_rule("analysis")
async def _can_access_analysis(session: AsyncSession, user: AuthUser, entity_id: UUID) -> bool:
    repository = SqlAlchemyAnalysisRunRepository(session)
    return (run := await repository.read(entity_id)) is not None and run.requested_by == user.id


__all__ = ["access_rule", "get_access_rule"]
