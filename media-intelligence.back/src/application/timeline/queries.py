"""Чтение окна Timeline текущей записи."""

from uuid import UUID

from ddf.application.utils import get_or_raise_not_found

from src.application.auth import AuthUser
from src.application.recordings.access import read_owned_recording
from src.application.recordings.repositories import RecordingRepository
from src.domain.timeline import TimelineRevision, TimelineRevisionStatus

from .dtos import TimelineItemResponse, TimelineWindowResponse
from .exceptions import TimelineNotReadyError
from .repositories import TimelineRevisionRepository

_DEFAULT_LIMIT = 500
_MAX_LIMIT = 2000


async def get_timeline_window(
    auth: AuthUser,
    recording_id: UUID,
    *,
    from_ms: int | None,
    to_ms: int | None,
    limit: int = _DEFAULT_LIMIT,
    recording_repository: RecordingRepository,
    timeline_revision_repository: TimelineRevisionRepository,
) -> TimelineWindowResponse:
    """Возвращает окно опубликованного Timeline. Полная запись по умолчанию не отдаётся."""

    recording = await read_owned_recording(auth, recording_id, recording_repository=recording_repository)
    if recording.current_timeline_revision_id is None:
        raise TimelineNotReadyError(recording_id)

    revision = await get_or_raise_not_found(
        timeline_revision_repository.read,
        recording.current_timeline_revision_id,
        TimelineRevision,
    )
    if revision.status is not TimelineRevisionStatus.READY:
        raise TimelineNotReadyError(recording_id)

    bounded_limit = min(max(limit, 1), _MAX_LIMIT)
    items = await timeline_revision_repository.list_items(
        revision.id,
        start_ms=from_ms,
        end_ms=to_ms,
        limit=bounded_limit,
    )
    return TimelineWindowResponse(
        recording_id=recording.id,
        timeline_revision_id=revision.id,
        status=revision.status,
        from_ms=from_ms,
        to_ms=to_ms,
        items=[TimelineItemResponse.model_validate(item) for item in items],
        created_at=revision.created_at,
        updated_at=revision.updated_at,
    )


__all__ = ["get_timeline_window"]
