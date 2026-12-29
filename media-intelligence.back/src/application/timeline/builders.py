from typing import Final, NamedTuple

from collections.abc import Sequence
from itertools import chain
from uuid import UUID

from src.domain.participants import SpeakerRevision
from src.domain.timeline import TimelineChapter, TimelineItem

from .dtos import TimelineChapterResponse, TimelineItemResponse

_MS_PER_SECOND: Final[int] = 1_000
_MS_PER_MINUTE: Final[int] = 60 * _MS_PER_SECOND
_MS_PER_HOUR: Final[int] = 60 * _MS_PER_MINUTE


class ResolvedSpeaker(NamedTuple):
    label: str | None
    participant_id: UUID | None


def format_webvtt_timestamp(ms: int) -> str:
    """Форматирует миллисекунды к WEBVTT timestamp."""
    clamped = max(0, ms)

    hours, rem = divmod(clamped, _MS_PER_HOUR)
    minutes, rem = divmod(rem, _MS_PER_MINUTE)
    seconds, millis = divmod(rem, _MS_PER_SECOND)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def resolve_speaker_display(speaker_key: str | None, speaker_revision: SpeakerRevision | None) -> ResolvedSpeaker:
    """Разрешает сырой ``speaker_key`` в отображаемое имя и ``participant_id`` по текущей ревизии спикеров."""

    if speaker_key is None:
        return ResolvedSpeaker(None, None)

    if speaker_revision is not None:
        cluster, participant = speaker_revision.resolve_raw_speaker(speaker_key)

        if participant is not None:
            return ResolvedSpeaker(participant.display_name, participant.id)

        if cluster is not None:
            return ResolvedSpeaker(cluster.display_label, None)

    fallback_label = speaker_key.rsplit(":", maxsplit=1)[-1]
    return ResolvedSpeaker(fallback_label, None)


def build_timeline_item_response(
    item: TimelineItem,
    *,
    speaker_revision: SpeakerRevision | None = None,
) -> TimelineItemResponse:
    label, participant_id = resolve_speaker_display(item.speaker_key, speaker_revision)
    return TimelineItemResponse(
        id=item.id,
        timeline_revision_id=item.timeline_revision_id,
        recording_id=item.recording_id,
        source_id=item.source_id,
        kind=item.kind,
        start_ms=item.start_ms,
        end_ms=item.end_ms,
        speaker_key=item.speaker_key,
        speaker_label=label,
        participant_id=participant_id,
        text=item.text,
        payload=dict(item.payload),
        created_at=item.created_at,
    )


def build_timeline_chapter_response(chapter: TimelineChapter) -> TimelineChapterResponse:
    return TimelineChapterResponse(
        id=chapter.id,
        timeline_revision_id=chapter.timeline_revision_id,
        recording_id=chapter.recording_id,
        position=chapter.position,
        start_ms=chapter.start_ms,
        end_ms=chapter.end_ms,
        title=chapter.title,
        summary=chapter.summary,
        preview_item_id=chapter.preview_item_id,
        created_at=chapter.created_at,
    )


def _format_chapter_cue(index: int, chapter: TimelineChapter) -> str:
    start_ts, end_ts = format_webvtt_timestamp(chapter.start_ms), format_webvtt_timestamp(chapter.end_ms)
    title = " ".join(chapter.title.split()) or f"Chapter {index}"
    return f"chapter-{index}\n{start_ts} --> {end_ts}\n{title}"


def render_chapters_webvtt(chapters: Sequence[TimelineChapter]) -> str:
    """Выполняет рендеринг главы оглавления в стандартный WebVTT ``CHAPTER`` трек для HTML5 видео-плеера."""

    cues = (_format_chapter_cue(i, chapter) for i, chapter in enumerate(chapters, start=1))
    return "\n\n".join(chain(("WEBVTT",), cues)) + "\n"


__all__ = [
    "build_timeline_chapter_response",
    "build_timeline_item_response",
    "format_webvtt_timestamp",
    "render_chapters_webvtt",
    "resolve_speaker_display",
]
