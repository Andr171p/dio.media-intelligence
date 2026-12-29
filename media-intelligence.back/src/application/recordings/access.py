from uuid import UUID

from ddf.application.exceptions import NotFoundError

from src.application.auth import Auth
from src.domain.recordings import Recording

from .repositories import RecordingRepository


async def read_owned_recording(
    auth: Auth,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    for_update: bool = False,
) -> Recording:
    """Получить свою запись."""

    read = recording_repository.read_for_update if for_update else recording_repository.read

    if (recording := await read(recording_id)) is None or recording.created_by != auth.id:
        raise NotFoundError(f"Recording with ID {recording_id} not found.")

    return recording


async def read_owned_recording_with_timeline(
    auth: Auth,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
) -> tuple[Recording, UUID]:
    """Возвращает принадлежащую пользователю запись и её активную опубликованную ``TimelineRevision``."""

    recording = await read_owned_recording(auth, recording_id, recording_repository=recording_repository)
    if (timeline_revision_id := recording.current_timeline_revision_id) is None:
        raise NotFoundError(f"Timeline for recording {recording_id} is not ready yet.")

    return recording, timeline_revision_id


__all__ = ["read_owned_recording", "read_owned_recording_with_timeline"]
