"""Проверка, что запись принадлежит текущему пользователю."""

from uuid import UUID

from ddf.application.exceptions import NotFoundError
from ddf.application.utils import get_or_raise_not_found

from src.application.auth import AuthUser
from src.domain.recordings import Recording

from .repositories import RecordingRepository


async def read_owned_recording(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    for_update: bool = False,
) -> Recording:
    reader = recording_repository.read_for_update if for_update else recording_repository.read
    recording = await get_or_raise_not_found(reader, recording_id, Recording)

    if recording.organization_id != auth.user.organization_id or recording.created_by != auth.id:
        raise NotFoundError(f"Recording {recording_id!r} was not found.")

    return recording
