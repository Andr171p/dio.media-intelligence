from uuid import UUID

from ddf.application.dtos import Page, Pagination

from src.application.auth import AuthUser
from src.application.participants import SpeakerRevisionRepository
from src.application.recordings import RecordingRepository, access
from src.domain.participants import SpeakerRevision

from .builders import (
    build_timeline_chapter_response,
    build_timeline_item_response,
    render_chapters_webvtt,
)
from .dtos import TimelineChapterResponse, TimelineFilterDTO, TimelineItemResponse
from .repositories import TimelineRevisionRepository


async def list_recording_timeline(
    auth: AuthUser,
    recording_id: UUID,
    pagination: Pagination,
    *,
    filters: TimelineFilterDTO | None = None,
    recording_repository: RecordingRepository,
    timeline_repository: TimelineRevisionRepository,
    speaker_repository: SpeakerRevisionRepository,
) -> Page[TimelineItemResponse]:
    recording, timeline_revision_id = await access.read_owned_recording_with_timeline(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )

    speaker_revision: SpeakerRevision | None = None
    if recording.current_speaker_revision_id is not None:
        speaker_revision = await speaker_repository.read(recording.current_speaker_revision_id)

    page = await timeline_repository.find_items(timeline_revision_id, pagination, filters=filters)
    return page.map(lambda item: build_timeline_item_response(item, speaker_revision=speaker_revision))


async def list_recording_chapters(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_repository: TimelineRevisionRepository,
) -> tuple[TimelineChapterResponse, ...]:
    _, timeline_revision_id = await access.read_owned_recording_with_timeline(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    chapters = await timeline_repository.list_chapters(timeline_revision_id)
    return tuple(build_timeline_chapter_response(chapter) for chapter in chapters)


async def export_recording_chapters_vtt(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    timeline_repository: TimelineRevisionRepository,
) -> str:
    _, timeline_revision_id = await access.read_owned_recording_with_timeline(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    chapters = await timeline_repository.list_chapters(timeline_revision_id)
    return render_chapters_webvtt(chapters)


__all__ = [
    "export_recording_chapters_vtt",
    "list_recording_chapters",
    "list_recording_timeline",
]
