from typing import Literal

from uuid import UUID

from ddf.application.exceptions import NotFoundError

from src.application.auth import AuthUser
from src.application.participants import SpeakerRevisionRepository
from src.application.recordings import RecordingRepository, access
from src.domain.participants import SpeakerRevision
from src.domain.recordings import Recording
from src.domain.subtitles import SubtitleCue, SubtitleTrack

from .builders import (
    build_subtitle_track_detail_response,
    build_subtitle_track_response,
    render_subtitles_srt,
    render_subtitles_webvtt,
)
from .dtos import SubtitleTrackDetailResponse, SubtitleTrackResponse
from .repositories import SubtitleTrackRepository


async def _load_owned_track_and_cues(
    auth: AuthUser,
    recording_id: UUID,
    track_id: UUID,
    *,
    source_id: UUID | None,
    recording_repository: RecordingRepository,
    subtitle_repository: SubtitleTrackRepository,
    speaker_repository: SpeakerRevisionRepository,
) -> tuple[Recording, SubtitleTrack, tuple[SubtitleCue, ...], SpeakerRevision | None, int]:
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    if (track := await subtitle_repository.read(track_id)) is None or track.recording_id != recording.id:
        raise NotFoundError(f"Subtitle track {track_id} not found.")

    offset_ms = 0
    if source_id is not None:
        if (source := next((s for s in recording.sources if s.id == source_id), None)) is None:
            raise NotFoundError(f"Source {source_id} not found on recording {recording_id}.")
        offset_ms = source.offset_ms

    cues = await subtitle_repository.list_cues(track.id)
    if source_id is not None:
        cues = tuple(cue for cue in cues if cue.source_id == source_id)

    speaker_revision: SpeakerRevision | None = None
    if recording.current_speaker_revision_id is not None:
        speaker_revision = await speaker_repository.read(recording.current_speaker_revision_id)

    return recording, track, cues, speaker_revision, offset_ms


async def list_recording_subtitle_tracks(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
    subtitle_repository: SubtitleTrackRepository,
) -> tuple[SubtitleTrackResponse, ...]:
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    if (timeline_revision_id := recording.current_timeline_revision_id) is None:
        return ()

    tracks = await subtitle_repository.list_by_timeline_revision(timeline_revision_id)
    return tuple(build_subtitle_track_response(track) for track in tracks)


async def get_recording_subtitle_track(
    auth: AuthUser,
    recording_id: UUID,
    track_id: UUID,
    *,
    source_id: UUID | None = None,
    recording_repository: RecordingRepository,
    subtitle_repository: SubtitleTrackRepository,
    speaker_repository: SpeakerRevisionRepository,
) -> SubtitleTrackDetailResponse:
    _, track, cues, speaker_revision, offset_ms = await _load_owned_track_and_cues(
        auth,
        recording_id,
        track_id,
        source_id=source_id,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
    return build_subtitle_track_detail_response(
        track,
        cues,
        speaker_revision=speaker_revision,
        offset_ms=offset_ms,
    )


async def export_recording_subtitles(
    auth: AuthUser,
    recording_id: UUID,
    track_id: UUID,
    *,
    fmt: Literal["vtt", "srt"],
    include_speakers: bool = True,
    source_id: UUID | None = None,
    recording_repository: RecordingRepository,
    subtitle_repository: SubtitleTrackRepository,
    speaker_repository: SpeakerRevisionRepository,
) -> str:
    _, _, cues, speaker_revision, offset_ms = await _load_owned_track_and_cues(
        auth,
        recording_id,
        track_id,
        source_id=source_id,
        recording_repository=recording_repository,
        subtitle_repository=subtitle_repository,
        speaker_repository=speaker_repository,
    )
    if fmt == "vtt":
        return render_subtitles_webvtt(
            cues,
            speaker_revision=speaker_revision,
            include_speakers=include_speakers,
            offset_ms=offset_ms,
        )
    return render_subtitles_srt(
        cues,
        speaker_revision=speaker_revision,
        include_speakers=include_speakers,
        offset_ms=offset_ms,
    )


__all__ = [
    "export_recording_subtitles",
    "get_recording_subtitle_track",
    "list_recording_subtitle_tracks",
]
