"""Чтение карточки записи."""

from uuid import UUID

from src.application.auth import AuthUser
from src.domain.recordings import Recording

from .access import read_owned_recording
from .repositories import RecordingRepository


async def get_recording(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
) -> Recording:
    """Возвращает запись текущего пользователя вместе с источниками."""

    return await read_owned_recording(auth, recording_id, recording_repository=recording_repository)
