"""Детерминированная сегментация речевой шкалы на экранные титры ``SubtitleCue`` за ``O(N)``.

Алгоритм работает за один проход по потоку слов без вызова LLM и без аллокаций промежуточных строк
на проверке переносов:

1. Аккумулятор текущего титра ``_CueAccumulator`` хранит строго возрастающий массив префиксных длин
   ``prefix_lens``, где ``prefix_lens[i]`` — длина строки ``" ".join(words[:i + 1])``. Добавление
   очередного слова обновляет ``prefix_lens`` за ``O(1)``.
2. Проверка «поместится ли титр в 2 строки по ``L = MAX_CHARS_PER_LINE`` символов» при новой общей
   длине ``T`` выполняется без единого ``str.join``:
   - если ``T <= L`` — всё помещается в одну строку (``O(1)``);
   - если ``T > 2 * L + 1`` — не существует разбиения даже в две полные строки (``O(1)``);
   - если ``L < T <= 2 * L + 1`` — разрыв после слова ``i`` заменяет один пробел на ``\\n``, давая
     длины строк ``left = prefix_lens[i]`` и ``right = T - left - 1``. Корректное разбиение
     существует тогда и только тогда, когда ``T - L - 1 <= prefix_lens[i] <= L``, что проверяется
     одним бинарным поиском ``bisect_left(prefix_lens, T - L - 1)`` за ``O(log K)`` (~3 сравнения).
3. Финальная балансировка строк ``wrap_cue_lines`` при закрытии титра также находит точку разрыва
   около ``T // 2`` через ``bisect_left`` за ``O(log K)`` и выполняет ``" ".join`` ровно один раз.
4. Финализация титров идёт с окном предпросмотра в 1 титр (single-cue lookahead), чтобы короткие
   реплики («Да», «Согласен») растягивались до ``MIN_READABLE_DURATION_MS``, не наезжая на начало
   следующего титра.
"""

from typing import Self

from bisect import bisect_left
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from itertools import accumulate
from uuid import UUID

from src.application.timeline.contracts import SpeechItemPayload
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
_FALLBACK_MIN_SPAN_MS = 1_500
_FALLBACK_MS_PER_CHAR = 65

_SENTENCE_ENDINGS = (".", "?", "!", "…")
_CLAUSE_ENDINGS = (",", ";", ":", "—", "–")


@dataclass(frozen=True, slots=True)
class _TimedWord:
    source_id: UUID
    speaker_key: str | None
    text: str
    start_ms: int
    end_ms: int


@dataclass(slots=True)
class _CueAccumulator:
    source_id: UUID
    speaker_key: str | None
    start_ms: int
    end_ms: int
    words: list[str] = field(default_factory=list)
    prefix_lens: list[int] = field(default_factory=list)

    @classmethod
    def from_first_word(cls, word: _TimedWord) -> Self:
        return cls(
            source_id=word.source_id,
            speaker_key=word.speaker_key,
            start_ms=word.start_ms,
            end_ms=word.end_ms,
            words=[word.text],
            prefix_lens=[len(word.text)],
        )

    @property
    def total_chars(self) -> int:
        return self.prefix_lens[-1]

    @property
    def span_ms(self) -> int:
        return self.end_ms - self.start_ms

    @property
    def last_word(self) -> str:
        return self.words[-1]

    def append(self, word: _TimedWord) -> None:
        self.words.append(word.text)
        self.prefix_lens.append(self.prefix_lens[-1] + 1 + len(word.text))
        self.end_ms = max(self.end_ms, word.end_ms)


def _can_fit_two_lines(
    prefix_lens: Sequence[int],
    candidate_len: int,
    *,
    max_chars_per_line: int = MAX_CHARS_PER_LINE,
) -> bool:
    """Проверяет за ``O(log K)`` без аллокаций строк, поместится ли кандидат в 2 строки по ``max_chars_per_line``."""

    if not prefix_lens:
        return True

    new_total = prefix_lens[-1] + 1 + candidate_len
    if new_total <= max_chars_per_line:
        return True

    if new_total > max_chars_per_line * MAX_LINES_PER_CUE + 1:
        return False

    min_left = new_total - max_chars_per_line - 1
    idx = bisect_left(prefix_lens, min_left)
    return idx < len(prefix_lens) and prefix_lens[idx] <= max_chars_per_line


def _greedy_wrap_fallback(words: Sequence[str], *, max_chars_per_line: int) -> tuple[str, ...]:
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


def _wrap_with_prefix_lens(
    words: Sequence[str],
    prefix_lens: Sequence[int],
    *,
    max_chars_per_line: int = MAX_CHARS_PER_LINE,
) -> tuple[str, ...]:
    if not words:
        return ()

    total = prefix_lens[-1]
    if total <= max_chars_per_line or len(words) == 1:
        return (" ".join(words),)

    min_left = total - max_chars_per_line - 1
    lo = bisect_left(prefix_lens, max(1, min_left))
    mid = bisect_left(prefix_lens, total // 2)

    best_idx: int | None = None
    best_diff = total + 1

    for candidate_idx in (mid - 1, mid, lo):
        if 0 <= candidate_idx < len(words) - 1:
            left_len = prefix_lens[candidate_idx]
            right_len = total - left_len - 1
            if left_len <= max_chars_per_line and right_len <= max_chars_per_line:
                diff = abs(left_len - right_len)
                if diff < best_diff:
                    best_diff = diff
                    best_idx = candidate_idx

    if best_idx is not None:
        split_at = best_idx + 1
        return " ".join(words[:split_at]), " ".join(words[split_at:])

    return _greedy_wrap_fallback(words, max_chars_per_line=max_chars_per_line)


def wrap_cue_lines(words: Sequence[str], *, max_chars_per_line: int = MAX_CHARS_PER_LINE) -> tuple[str, ...]:
    """Балансирует список слов в 1 или 2 строки без превышения ``max_chars_per_line`` за ``O(K)``."""

    if not words:
        return ()

    prefix_lens = tuple(accumulate((len(w) for w in words), lambda acc, length: acc + 1 + length))
    return _wrap_with_prefix_lens(words, prefix_lens, max_chars_per_line=max_chars_per_line)


def _iter_item_words(item: TimelineItem) -> Iterator[_TimedWord]:
    payload = SpeechItemPayload.model_validate(item.payload)

    if payload.words:

        yielded = False

        for word in payload.words:
            cleaned = word.text.strip()
            if not cleaned:
                continue

            yielded = True

            yield _TimedWord(
                source_id=item.source_id,
                speaker_key=item.speaker_key,
                text=cleaned,
                start_ms=word.start_ms,
                end_ms=max(word.start_ms, word.end_ms),
            )

        if yielded:
            return

    if not item.text:
        return

    tokens = item.text.split()
    if not tokens:
        return

    total_chars = max(1, sum(len(token) for token in tokens))
    segment_start = item.start_ms
    estimated_span = max(_FALLBACK_MIN_SPAN_MS, len(item.text) * _FALLBACK_MS_PER_CHAR)
    segment_end = (
        item.end_ms if item.end_ms is not None and item.end_ms > segment_start else segment_start + estimated_span
    )
    span = max(len(tokens), segment_end - segment_start)

    cursor_chars = 0
    for token in tokens:
        word_start = segment_start + (cursor_chars * span) // total_chars
        cursor_chars += len(token)
        word_end = max(word_start, segment_start + (cursor_chars * span) // total_chars)
        yield _TimedWord(
            source_id=item.source_id,
            speaker_key=item.speaker_key,
            text=token,
            start_ms=word_start,
            end_ms=word_end,
        )


def _should_split_before(acc: _CueAccumulator, candidate: _TimedWord) -> bool:
    if candidate.source_id != acc.source_id or candidate.speaker_key != acc.speaker_key:
        return True

    if candidate.end_ms - acc.start_ms > MAX_CUE_DURATION_MS:
        return True

    if not _can_fit_two_lines(acc.prefix_lens, len(candidate.text)):
        return True

    chars = acc.total_chars
    span = acc.span_ms
    gap_ms = candidate.start_ms - acc.end_ms

    if gap_ms >= PAUSE_SPLIT_THRESHOLD_MS and (chars >= _MIN_PAUSE_SPLIT_CHARS or span >= MIN_READABLE_DURATION_MS):
        return True

    last_text = acc.last_word
    if last_text.endswith(_SENTENCE_ENDINGS) and (
        chars >= _MIN_SENTENCE_SPLIT_CHARS or span >= _MIN_SENTENCE_SPLIT_SPAN_MS
    ):
        return True

    return bool(
        last_text.endswith(_CLAUSE_ENDINGS) and (chars >= _MIN_CLAUSE_SPLIT_CHARS or span >= _MIN_CLAUSE_SPLIT_SPAN_MS)
    )


def _finalize_cue(
    acc: _CueAccumulator,
    *,
    track_id: UUID,
    cue_index: int,
    next_start_ms: int | None,
    now: datetime,
) -> SubtitleCue:
    start_ms = acc.start_ms
    raw_end_ms = max(start_ms, acc.end_ms)

    if raw_end_ms - start_ms < MIN_READABLE_DURATION_MS:
        desired_end = start_ms + MIN_READABLE_DURATION_MS
        end_ms = max(raw_end_ms, min(desired_end, next_start_ms)) if next_start_ms is not None else desired_end
    else:
        end_ms = raw_end_ms

    wrapped = _wrap_with_prefix_lens(acc.words, acc.prefix_lens)
    return SubtitleCue(
        track_id=track_id,
        source_id=acc.source_id,
        cue_index=cue_index,
        start_ms=start_ms,
        end_ms=end_ms,
        speaker_key=acc.speaker_key,
        text="\n".join(wrapped),
        created_at=now,
        updated_at=now,
    )


def segment_speech_items_to_cues(
    track_id: UUID,
    items: Sequence[TimelineItem],
    *,
    now: datetime,
) -> tuple[SubtitleCue, ...]:
    """Строит экранные титры ``SubtitleCue`` за один потоковый проход по словам шкалы."""

    cues: list[SubtitleCue] = []
    pending_acc: _CueAccumulator | None = None
    active_acc: _CueAccumulator | None = None

    for item in items:
        if item.kind is not TimelineItemKind.SPEECH:
            continue

        for word in _iter_item_words(item):
            if active_acc is None:
                active_acc = _CueAccumulator.from_first_word(word)
                continue

            if _should_split_before(active_acc, word):
                if pending_acc is not None:
                    cues.append(
                        _finalize_cue(
                            pending_acc,
                            track_id=track_id,
                            cue_index=len(cues),
                            next_start_ms=active_acc.start_ms,
                            now=now,
                        ),
                    )
                pending_acc = active_acc
                active_acc = _CueAccumulator.from_first_word(word)
            else:
                active_acc.append(word)

    if pending_acc is not None and active_acc is not None:
        cues.append(
            _finalize_cue(
                pending_acc,
                track_id=track_id,
                cue_index=len(cues),
                next_start_ms=active_acc.start_ms,
                now=now,
            ),
        )

    if active_acc is not None:
        cues.append(
            _finalize_cue(
                active_acc,
                track_id=track_id,
                cue_index=len(cues),
                next_start_ms=None,
                now=now,
            ),
        )

    return tuple(cues)


__all__ = ["segment_speech_items_to_cues", "wrap_cue_lines"]
