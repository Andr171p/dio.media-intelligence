"""Генерация тематического оглавления (глав) для тайм-лайна медиа-записи.

Алгоритм работы:
1. Предварительная оценка: за один проход по тайм-лайну вычисляются фактическая длительность,
   количество речевых сегментов и первый визуальный кадр. Если запись слишком короткая,
   малоинформативная или LLM не сконфигурирована — сразу возвращается одна обзорная глава.
2. Сжатие контекста (Bucketing): длинный тайм-лайн нарезается на фиксированное число временных
   корзин (до ``_MAX_DIGEST_BUCKETS``). В каждую корзину попадает сжатый текст речи и первый
   уникальный визуальный якорь ``[V#i]``, что удерживает размер промпта в рамках контекстного окна.
3. Генерация и нормализация: LLM возвращает черновик глав со ссылками на визуальные якоря.
   Результат сортируется, очищается от микро-глав (меньше ``_MIN_CHAPTER_SPAN_MS``), выравнивается
   от 0 мс до конца записи без разрывов и проходит финальную доменную валидацию.
4. Graceful degradation: любая ошибка конфигурации или структурированного вывода LLM перехватывается
   и преобразуется в одну базовую главу с фиксацией причины в ``limitations``.
"""

from typing import Final

import logging
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from operator import attrgetter
from uuid import UUID

from src.application.llm import LlmStructuredOutputError, LlmUnavailableError, llm_client
from src.application.prompts.chapters import CHAPTERS_PROMPT
from src.domain.recordings import Recording
from src.domain.timeline import TimelineChapter, TimelineItem, TimelineItemKind, logic

from .dtos import DraftChapterLLMItem, GeneratedChaptersLLMOutput

logger = logging.getLogger(__name__)

_MIN_DURATION_FOR_LLM_CHAPTERS_MS: Final[int] = 90_000
_MIN_SPEECH_ITEMS_FOR_LLM_CHAPTERS: Final[int] = 3
_MAX_DIGEST_BUCKETS: Final[int] = 90
_MIN_BUCKET_SPAN_MS: Final[int] = 30_000
_MIN_CHAPTER_SPAN_MS: Final[int] = 10_000
_MAX_SPEECH_CHARS_PER_BUCKET: Final[int] = 260
_MIN_SAFE_DURATION_MS: Final[int] = 1_000

_CHAPTERS_SYSTEM_PROMPT = ...


@dataclass(frozen=True, slots=True)
class _TimelineStats:
    safe_duration_ms: int
    speech_count: int
    first_visual_id: UUID | None


@dataclass(frozen=True, slots=True)
class _DigestPayload:
    prompt_text: str
    visual_anchors: tuple[TimelineItem, ...]


def _ceil_div(numerator: int, denominator: int) -> int:
    return (numerator + denominator - 1) // denominator


def _format_mm_ss(ms: int) -> str:
    total_sec = max(0, ms) // 1_000

    hours, rem = divmod(total_sec, 3_600)
    minutes, seconds = divmod(rem, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours > 0 else f"{minutes:02d}:{seconds:02d}"


def _truncate(text: str, limit: int) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1].rstrip() + "…"


def _collect_timeline_stats(items: Sequence[TimelineItem], duration_ms: int) -> _TimelineStats:
    """Собирает базовую статистику тайм-лайна за один проход."""

    max_end = max(_MIN_SAFE_DURATION_MS, duration_ms)
    speech_count = 0
    first_visual_id: UUID | None = None

    for item in items:
        item_end = item.end_ms if item.end_ms is not None else item.start_ms + _MIN_SAFE_DURATION_MS
        max_end = max(max_end, item_end)

        if item.kind is TimelineItemKind.SPEECH and item.text:
            speech_count += 1

        elif item.kind is TimelineItemKind.VISUAL and first_visual_id is None:
            first_visual_id = item.id

    return _TimelineStats(safe_duration_ms=max_end, speech_count=speech_count, first_visual_id=first_visual_id)


def _single_fallback_chapter(
    *,
    recording: Recording,
    timeline_revision_id: UUID,
    duration_ms: int,
    preview_item_id: UUID | None,
    now: datetime,
) -> tuple[TimelineChapter, ...]:
    safe_duration = max(_MIN_SAFE_DURATION_MS, duration_ms)
    chapter = TimelineChapter(
        timeline_revision_id=timeline_revision_id,
        recording_id=recording.id,
        position=0,
        start_ms=0,
        end_ms=safe_duration,
        title=recording.title,
        summary=None,
        preview_item_id=preview_item_id,
        created_at=now,
        updated_at=now,
    )
    logic.validate_chapters(
        (chapter,),
        recording_id=recording.id,
        timeline_revision_id=timeline_revision_id,
        duration_ms=safe_duration,
    )
    return (chapter,)


def _group_digest_buckets(
    items: Sequence[TimelineItem],
    *,
    bucket_span: int,
    buckets_count: int,
) -> tuple[list[list[str]], dict[int, tuple[int, TimelineItem]], tuple[TimelineItem, ...]]:
    speech_buckets: list[list[str]] = [[] for _ in range(buckets_count)]
    speech_lengths: list[int] = [0] * buckets_count
    visual_by_bucket: dict[int, tuple[int, TimelineItem]] = {}
    visual_anchors: list[TimelineItem] = []

    for item in items:
        if not item.text:
            continue

        b_idx = min(buckets_count - 1, max(0, item.start_ms // bucket_span))

        if item.kind is TimelineItemKind.SPEECH:
            if speech_lengths[b_idx] < _MAX_SPEECH_CHARS_PER_BUCKET:
                snippet = _truncate(item.text, 140)
                speech_buckets[b_idx].append(snippet)
                speech_lengths[b_idx] += len(snippet)

        elif item.kind is TimelineItemKind.VISUAL and b_idx not in visual_by_bucket:
            visual_by_bucket[b_idx] = (len(visual_anchors), item)
            visual_anchors.append(item)

    return speech_buckets, visual_by_bucket, tuple(visual_anchors)


def _build_timeline_digest(recording: Recording, items: Sequence[TimelineItem], *, duration_ms: int) -> _DigestPayload:
    bucket_span = max(_MIN_BUCKET_SPAN_MS, _ceil_div(duration_ms, _MAX_DIGEST_BUCKETS))
    buckets_count = max(1, _ceil_div(duration_ms, bucket_span))

    speech_buckets, visual_by_bucket, visual_anchors = _group_digest_buckets(
        items,
        bucket_span=bucket_span,
        buckets_count=buckets_count,
    )

    lines: list[str] = [
        f"Название записи: {recording.title}",
        f"Общая длительность: {duration_ms} мс ({_format_mm_ss(duration_ms)})",
    ]

    if recording.language:
        lines.append(f"Язык записи: {recording.language}")
    if recording.context:
        lines.append(f"Контекст и глоссарий от пользователя:\n{_truncate(recording.context, 1500)}")

    lines.append("\nХронологический дайджест шкалы:")

    for b_idx in range(buckets_count):
        speech_part = " ".join(speech_buckets[b_idx]).strip()
        vis_entry = visual_by_bucket.get(b_idx)

        if not speech_part and vis_entry is None:
            continue

        b_start = b_idx * bucket_span
        row_parts = [f"[{b_start} ms | {_format_mm_ss(b_start)}]"]

        if speech_part:
            row_parts.append(f"Речь: {_truncate(speech_part, 240)}")

        if vis_entry is not None:
            v_idx, v_item = vis_entry
            row_parts.append(f"[V#{v_idx}] Экран: {_truncate(v_item.text or '', 160)}")

        lines.append(" | ".join(row_parts))

    return _DigestPayload(prompt_text="\n".join(lines), visual_anchors=visual_anchors)


def _resolve_chapter_preview(
    draft: DraftChapterLLMItem,
    *,
    end_ms: int,
    visual_anchors: Sequence[TimelineItem],
    anchor_starts: Sequence[int],
) -> UUID | None:
    """Подбирает визуальный кадр для обложки главы: сначала по подсказке LLM, иначе первый в окне."""

    idx = draft.preview_anchor_index

    if idx is not None and 0 <= idx < len(visual_anchors):
        candidate = visual_anchors[idx]
        if draft.start_ms <= candidate.start_ms < end_ms:
            return candidate.id

    pos = bisect_left(anchor_starts, draft.start_ms)

    if pos < len(visual_anchors) and visual_anchors[pos].start_ms < end_ms:
        return visual_anchors[pos].id

    return None


def _normalize_llm_chapters(
    drafts: Sequence[DraftChapterLLMItem],
    *,
    recording: Recording,
    timeline_revision_id: UUID,
    duration_ms: int,
    visual_anchors: Sequence[TimelineItem],
    now: datetime,
) -> tuple[TimelineChapter, ...]:
    ordered = sorted(drafts, key=attrgetter("start_ms"))

    filtered: list[DraftChapterLLMItem] = []
    for item in ordered:
        if not filtered:
            filtered.append(item.model_copy(update={"start_ms": 0}))
            continue

        clamped_start = min(max(0, item.start_ms), duration_ms - 1)

        if clamped_start - filtered[-1].start_ms < _MIN_CHAPTER_SPAN_MS:
            continue

        if duration_ms - clamped_start < _MIN_CHAPTER_SPAN_MS:
            continue

        filtered.append(item.model_copy(update={"start_ms": clamped_start}))

    if not filtered:
        first_preview = visual_anchors[0].id if visual_anchors else None
        return _single_fallback_chapter(
            recording=recording,
            timeline_revision_id=timeline_revision_id,
            duration_ms=duration_ms,
            preview_item_id=first_preview,
            now=now,
        )

    sorted_anchors = tuple(sorted(visual_anchors, key=attrgetter("start_ms")))
    anchor_starts = [sa.start_ms for sa in sorted_anchors]

    chapters: list[TimelineChapter] = []

    for position, draft in enumerate(filtered):
        end_ms = filtered[position + 1].start_ms if position + 1 < len(filtered) else duration_ms
        preview_id = _resolve_chapter_preview(
            draft,
            end_ms=end_ms,
            visual_anchors=sorted_anchors,
            anchor_starts=anchor_starts,
        )
        summary = draft.summary.strip() if draft.summary else ""

        chapters.append(
            TimelineChapter(
                timeline_revision_id=timeline_revision_id,
                recording_id=recording.id,
                position=position,
                start_ms=draft.start_ms,
                end_ms=end_ms,
                title=draft.title.strip(),
                summary=summary or None,
                preview_item_id=preview_id,
                created_at=now,
                updated_at=now,
            ),
        )

    result = tuple(chapters)
    logic.validate_chapters(
        result,
        recording_id=recording.id,
        timeline_revision_id=timeline_revision_id,
        duration_ms=duration_ms,
    )
    return result


async def build_chapters_for_timeline(
    recording: Recording,
    *,
    timeline_revision_id: UUID,
    items: Sequence[TimelineItem],
    duration_ms: int,
    now: datetime,
) -> tuple[tuple[TimelineChapter, ...], dict[str, object] | None]:
    """Строит непрерывное оглавление ``TimelineChapter``.

    При недоступности LLM не прерывает подготовку: возвращает базовую главу
    на всю запись и описание деградации для ``Recording.limitations``.
    """

    stats = _collect_timeline_stats(items, duration_ms)

    def fallback(limitation: dict[str, object] | None) -> tuple[tuple[TimelineChapter, ...], dict[str, object] | None]:
        chapters_ = _single_fallback_chapter(
            recording=recording,
            timeline_revision_id=timeline_revision_id,
            duration_ms=stats.safe_duration_ms,
            preview_item_id=stats.first_visual_id,
            now=now,
        )
        return chapters_, limitation

    if (
        stats.safe_duration_ms < _MIN_DURATION_FOR_LLM_CHAPTERS_MS
        or stats.speech_count < _MIN_SPEECH_ITEMS_FOR_LLM_CHAPTERS
    ):
        return fallback(None)

    digest = _build_timeline_digest(recording, items, duration_ms=stats.safe_duration_ms)

    try:
        generated = await llm_client.generate_structured(
            task="chapters",
            system_prompt=CHAPTERS_PROMPT.system_prompt,
            user_prompt=digest.prompt_text,
            response_schema=GeneratedChaptersLLMOutput,
            temperature=CHAPTERS_PROMPT.temperature,
        )
    except (LlmUnavailableError, LlmStructuredOutputError) as exc:
        logger.warning("Chapter generation degraded for recording=%s: %s", recording.id, exc)
        return fallback({"reason": exc.error_code, "message": exc.message})

    chapters = _normalize_llm_chapters(
        generated.chapters,
        recording=recording,
        timeline_revision_id=timeline_revision_id,
        duration_ms=stats.safe_duration_ms,
        visual_anchors=digest.visual_anchors,
        now=now,
    )
    return chapters, None


__all__ = ["build_chapters_for_timeline"]
