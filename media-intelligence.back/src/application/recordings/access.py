from uuid import UUID

from ddf.application.exceptions import NotFoundError

from src.application.auth import Auth
from src.application.recordings import RecordingRepository
from src.domain.recordings import Recording


async def read_owned_recording(
    auth: Auth,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    for_update: bool = False,
) -> Recording:
    """Получить свои записи."""

    read = recording_repository.read_for_update if for_update else recording_repository.read

    if (recording := await read(recording_id)) is None or recording.created_by != auth.id:
        raise NotFoundError(f"Recording with ID {recording_id} not found.")

    return recording


__all__ = ["read_owned_recording"]
