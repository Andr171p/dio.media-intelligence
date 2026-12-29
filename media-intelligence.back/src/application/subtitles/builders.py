from collections.abc import Sequence

from src.application.timeline.builders import format_webvtt_timestamp, resolve_speaker_display
from src.domain.participants import SpeakerRevision
from src.domain.subtitles import SubtitleCue, SubtitleTrack

from .dtos import SubtitleCueResponse, SubtitleTrackDetailResponse, SubtitleTrackResponse


def format_srt_timestamp(ms: int) -> str:
    clamped = max(0, ms)
    hours, rem = divmod(clamped, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def _escape_webvtt_voice(name: str) -> str:
    return name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").strip()


def build_subtitle_track_response(track: SubtitleTrack) -> SubtitleTrackResponse:
    return SubtitleTrackResponse(
        id=track.id,
        recording_id=track.recording_id,
        timeline_revision_id=track.timeline_revision_id,
        kind=track.kind,
        language=track.language,
        source_track_id=track.source_track_id,
        status=track.status,
        cues_count=track.cues_count,
        failure_code=track.failure_code,
        created_at=track.created_at,
        updated_at=track.updated_at,
    )


def build_subtitle_cue_response(
    cue: SubtitleCue,
    *,
    speaker_revision: SpeakerRevision | None = None,
    offset_ms: int = 0,
) -> SubtitleCueResponse:
    label, participant_id = resolve_speaker_display(cue.speaker_key, speaker_revision)
    shifted_start = max(0, cue.start_ms - offset_ms)
    shifted_end = max(shifted_start, cue.end_ms - offset_ms)
    return SubtitleCueResponse(
        id=cue.id,
        source_id=cue.source_id,
        cue_index=cue.cue_index,
        start_ms=shifted_start,
        end_ms=shifted_end,
        speaker_key=cue.speaker_key,
        speaker_label=label,
        participant_id=participant_id,
        text=cue.text,
    )


def build_subtitle_track_detail_response(
    track: SubtitleTrack,
    cues: Sequence[SubtitleCue],
    *,
    speaker_revision: SpeakerRevision | None = None,
    offset_ms: int = 0,
) -> SubtitleTrackDetailResponse:
    return SubtitleTrackDetailResponse(
        track=build_subtitle_track_response(track),
        cues=tuple(
            build_subtitle_cue_response(cue, speaker_revision=speaker_revision, offset_ms=offset_ms) for cue in cues
        ),
    )


def render_subtitles_webvtt(
    cues: Sequence[SubtitleCue],
    *,
    speaker_revision: SpeakerRevision | None = None,
    include_speakers: bool = True,
    offset_ms: int = 0,
) -> str:
    blocks = ["WEBVTT"]
    for idx, cue in enumerate(cues, start=1):
        start_ts = format_webvtt_timestamp(max(0, cue.start_ms - offset_ms))
        end_ts = format_webvtt_timestamp(max(0, cue.end_ms - offset_ms))
        body = cue.text
        if include_speakers:
            label, _ = resolve_speaker_display(cue.speaker_key, speaker_revision)
            if label:
                body = f"<v {_escape_webvtt_voice(label)}>{body}"
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n{body}")
    return "\n\n".join(blocks) + "\n"


def render_subtitles_srt(
    cues: Sequence[SubtitleCue],
    *,
    speaker_revision: SpeakerRevision | None = None,
    include_speakers: bool = True,
    offset_ms: int = 0,
) -> str:
    blocks: list[str] = []
    previous_speaker: str | None = None

    for idx, cue in enumerate(cues, start=1):
        start_ts = format_srt_timestamp(max(0, cue.start_ms - offset_ms))
        end_ts = format_srt_timestamp(max(0, cue.end_ms - offset_ms))
        body = cue.text
        if include_speakers:
            label, _ = resolve_speaker_display(cue.speaker_key, speaker_revision)
            if label and label != previous_speaker:
                body = f"[{label}] {body}"
            previous_speaker = label
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n{body}")

    return "\n\n".join(blocks) + ("\n" if blocks else "")


__all__ = [
    "build_subtitle_cue_response",
    "build_subtitle_track_detail_response",
    "build_subtitle_track_response",
    "format_srt_timestamp",
    "render_subtitles_srt",
    "render_subtitles_webvtt",
]
