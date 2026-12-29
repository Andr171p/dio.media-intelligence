from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.subtitles import SubtitleCue
from src.domain.timeline import TimelineItem, TimelineItemKind

MAX_CHARS_PER_LINE = 42
MAX_LINES_PER_CUE = 2
MAX_CUE_DURATION_MS = 6_000
MIN_READABLE_DURATION_MS = 1_000
PAUSE_SPLIT_THRESHOLD_MS = 450

_MIN_PAUSE_SPLIT_CHARS = 12
_MIN_SENTENCE_SPLIT_CHARS = 16
_MIN_SENTENCE_SPLIT_SPAN_MS = 1_200
_MIN_CLAUSE_SPLIT_CHARS = 48
_MIN_CLAUSE_SPLIT_SPAN_MS = 3_500

_SENTENCE_ENDINGS = (".", "?", "!", "…")
_CLAUSE_ENDINGS = (",", ";", ":", "—", "–")


@dataclass(frozen=True, slots=True)
class _TimedWord:
    source_id: UUID
    speaker_key: str | None
    text: str
    start_ms: int
    end_ms: int


def wrap_cue_lines(words: Sequence[str], *, max_chars_per_line: int = MAX_CHARS_PER_LINE) -> tuple[str, ...]:
    """Балансирует список слов в 1 или 2 строки без превышения ``max_chars_per_line``."""

    joined = " ".join(words)
    if len(joined) <= max_chars_per_line:
        return (joined,) if joined else ()

    best_split: tuple[str, str] | None = None
    best_diff = 10_000

    for idx in range(1, len(words)):
        left, right = " ".join(words[:idx]), " ".join(words[idx:])

        if len(left) <= max_chars_per_line and len(right) <= max_chars_per_line:
            diff = abs(len(left) - len(right))
            if diff < best_diff:
                best_diff = diff
                best_split = (left, right)

    if best_split is not None:
        return best_split

    lines: list[str] = []
    current: list[str] = []

    current_len = 0

    for word in words:
        addition = len(word) if not current else len(word) + 1

        if current and current_len + addition > max_chars_per_line:
            lines.append(" ".join(current))
            current = [word]
            current_len = len(word)
        else:
            current.append(word)
            current_len += addition

    if current:
        lines.append(" ".join(current))

    return tuple(lines)


def _fits_single_cue(words: Sequence[str]) -> bool:
    if len(words) <= 1:
        return True

    lines = wrap_cue_lines(words)
    return len(lines) <= MAX_LINES_PER_CUE and all(len(line) <= MAX_CHARS_PER_LINE for line in lines)


def _extract_item_words(item: TimelineItem) -> list[_TimedWord]:
    raw_words = item.payload.get("words")
    extracted: list[_TimedWord] = []

    if isinstance(raw_words, list) and raw_words:
        for raw in raw_words:
            if not isinstance(raw, dict):
                continue

            text = str(raw.get("text") or "").strip()
            if not text:
                continue

            word_start = max(0, int(raw.get("start_ms") or item.start_ms))
            word_end = max(word_start, int(raw.get("end_ms") or word_start))

            extracted.append(
                _TimedWord(
                    source_id=item.source_id,
                    speaker_key=item.speaker_key,
                    text=text,
                    start_ms=word_start,
                    end_ms=word_end,
                ),
            )

        if extracted:
            return extracted

    if not item.text or not item.text.strip():
        return []

    tokens = item.text.split()
    if not tokens:
        return []

    total_chars = max(1, sum(len(token) for token in tokens))
    segment_start = item.start_ms
    estimated_span = max(1_500, len(item.text) * 65)
    segment_end = (
        item.end_ms if item.end_ms is not None and item.end_ms > segment_start else segment_start + estimated_span
    )
    span = max(len(tokens), segment_end - segment_start)

    cursor_chars = 0
    for token in tokens:
        word_start = segment_start + (cursor_chars * span) // total_chars
        cursor_chars += len(token)
        word_end = max(word_start, segment_start + (cursor_chars * span) // total_chars)
        extracted.append(
            _TimedWord(
                source_id=item.source_id,
                speaker_key=item.speaker_key,
                text=token,
                start_ms=word_start,
                end_ms=word_end,
            ),
        )
    return extracted


def _should_split_before(current: Sequence[_TimedWord], candidate: _TimedWord) -> bool:
    if not current:
        return False

    first, last = current[0], current[-1]

    if candidate.source_id != first.source_id or candidate.speaker_key != first.speaker_key:
        return True

    if candidate.end_ms - first.start_ms > MAX_CUE_DURATION_MS:
        return True

    candidate_words = [*(w.text for w in current), candidate.text]
    if not _fits_single_cue(candidate_words):
        return True

    current_chars = sum(len(w.text) for w in current) + max(0, len(current) - 1)
    current_span = last.end_ms - first.start_ms
    gap_ms = candidate.start_ms - last.end_ms

    if gap_ms >= PAUSE_SPLIT_THRESHOLD_MS and (
        current_chars >= _MIN_PAUSE_SPLIT_CHARS or current_span >= MIN_READABLE_DURATION_MS
    ):
        return True

    if last.text.endswith(_SENTENCE_ENDINGS) and (
        current_chars >= _MIN_SENTENCE_SPLIT_CHARS or current_span >= _MIN_SENTENCE_SPLIT_SPAN_MS
    ):
        return True

    return bool(
        last.text.endswith(_CLAUSE_ENDINGS)
        and (current_chars >= _MIN_CLAUSE_SPLIT_CHARS or current_span >= _MIN_CLAUSE_SPLIT_SPAN_MS)
    )


def segment_speech_items_to_cues(
    track_id: UUID,
    items: Sequence[TimelineItem],
    *,
    now: datetime,
) -> tuple[SubtitleCue, ...]:
    """Детерминированно режет речевые элементы шкалы на экранные титры (0 токенов LLM)."""

    ordered_items = sorted(
        (item for item in items if item.kind is TimelineItemKind.SPEECH),
        key=lambda i: (i.start_ms, i.id),
    )

    all_words: list[_TimedWord] = []
    for item in ordered_items:
        all_words.extend(_extract_item_words(item))

    if not all_words:
        return ()

    raw_groups: list[list[_TimedWord]] = []
    current_group: list[_TimedWord] = []

    for word in all_words:
        if _should_split_before(current_group, word):
            raw_groups.append(current_group)
            current_group = [word]
        else:
            current_group.append(word)

    if current_group:
        raw_groups.append(current_group)

    cues: list[SubtitleCue] = []
    for cue_index, group in enumerate(raw_groups):
        start_ms = group[0].start_ms
        raw_end_ms = max(start_ms, group[-1].end_ms)

        if raw_end_ms - start_ms < MIN_READABLE_DURATION_MS:
            desired_end = start_ms + MIN_READABLE_DURATION_MS
            if cue_index + 1 < len(raw_groups):
                next_start = raw_groups[cue_index + 1][0].start_ms
                end_ms = max(raw_end_ms, min(desired_end, next_start))
            else:
                end_ms = desired_end
        else:
            end_ms = raw_end_ms

        wrapped = wrap_cue_lines([w.text for w in group])
        cues.append(
            SubtitleCue(
                track_id=track_id,
                source_id=group[0].source_id,
                cue_index=cue_index,
                start_ms=start_ms,
                end_ms=end_ms,
                speaker_key=group[0].speaker_key,
                text="\n".join(wrapped),
                created_at=now,
                updated_at=now,
            ),
        )

    return tuple(cues)


__all__ = ["segment_speech_items_to_cues", "wrap_cue_lines"]
