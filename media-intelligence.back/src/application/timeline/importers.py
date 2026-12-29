from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import ijson

from src.domain.recordings import RecordingSource
from src.domain.timeline import TimelineItem, TimelineItemKind

from .contracts import (
    SpeakerOverlapArtifact,
    SpeechItemPayload,
    TimedWordPayload,
    TranscriptSegmentArtifact,
    VisualObservationArtifact,
)

TIMELINE_IMPORT_BATCH_SIZE = 500


@dataclass(frozen=True, slots=True)
class TranscriptImportSummary:
    items_count: int
    speaker_overlaps: tuple[dict[str, object], ...]


def prefix_speaker_key(source_position: int, raw_speaker: str | None) -> str | None:
    return None if raw_speaker is None or not raw_speaker.strip() else f"s{source_position}:{raw_speaker.strip()}"


async def iter_ndjson_lines(chunks: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    """Потоково режет байтовый поток ``application/x-ndjson`` на непустые строки с ``O(1)`` памятью.

    Алгоритм избегает квадратичных сдвигов ``bytearray`` на мелких строках внутри одного чанка:
    курсор ``offset`` шагает по ``memoryview(buffer)`` до исчерпания символов ``\\n`` в текущем чанке,
    после чего обработанный префикс буфера удаляется одним срезом ``del buffer[:offset]``.
    """

    buffer = bytearray()
    offset = 0

    async for chunk in chunks:
        if not chunk:
            continue

        buffer.extend(chunk)
        view = memoryview(buffer)

        while (newline := buffer.find(b"\n", offset)) != -1:
            line = bytes(view[offset:newline]).strip()
            offset = newline + 1
            if line:
                yield line

        view.release()

        if offset:
            del buffer[:offset]
            offset = 0

    if tail := bytes(buffer).strip():
        yield tail


def _normalize_overlap_entry(overlap: SpeakerOverlapArtifact, *, source: RecordingSource) -> dict[str, object]:
    return {
        "source_id": str(source.id),
        "source_position": source.position,
        "left_chunk_index": overlap.left_chunk_index,
        "right_chunk_index": overlap.right_chunk_index,
        "zone_start_ms": overlap.zone_start_ms + source.offset_ms,
        "zone_end_ms": overlap.zone_end_ms + source.offset_ms,
        "left_speaker": prefix_speaker_key(source.position, overlap.left_speaker),
        "right_speaker": prefix_speaker_key(source.position, overlap.right_speaker),
        "overlap_ms": overlap.overlap_ms,
        "left_zone_ms": overlap.left_zone_ms,
        "right_zone_ms": overlap.right_zone_ms,
        "matched_words": overlap.matched_words,
    }


def _build_speech_timeline_item(
    segment: TranscriptSegmentArtifact,
    *,
    segment_index: int,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    now: datetime,
) -> TimelineItem | None:
    text = segment.text.strip()
    if not text:
        return None

    offset = source.offset_ms
    words = tuple(
        TimedWordPayload(
            text=cleaned,
            start_ms=word.started_ms + offset,
            end_ms=max(word.started_ms + offset, word.ended_ms + offset),
            confidence=word.confidence,
        )
        for word in segment.words
        if (cleaned := word.text.strip())
    )

    if segment.started_ms is not None:
        start_ms = segment.started_ms + offset
    elif words:
        start_ms = words[0].start_ms
    else:
        start_ms = offset

    if segment.ended_ms is not None:
        end_ms: int | None = max(start_ms, segment.ended_ms + offset)
    elif words:
        end_ms = max(start_ms, words[-1].end_ms)
    else:
        end_ms = None

    segment_id = str(segment.id) if str(segment.id) else str(segment_index)
    payload = SpeechItemPayload(
        segment_id=segment_id,
        confidence=segment.confidence,
        words=words,
    ).model_dump(exclude_none=True, exclude_defaults=True)
    payload["segment_id"] = segment_id

    return TimelineItem(
        timeline_revision_id=timeline_revision_id,
        recording_id=recording_id,
        source_id=source.id,
        kind=TimelineItemKind.SPEECH,
        start_ms=start_ms,
        end_ms=end_ms,
        import_key=f"s{source.position}:speech:{segment_index}:{segment_id}",
        speaker_key=prefix_speaker_key(source.position, segment.speaker),
        text=text,
        payload=payload,
        created_at=now,
        updated_at=now,
    )


def _drain_transcript_sinks(
    *,
    segments_sink: list[object],
    overlaps_sink: list[object],
    overlaps: list[dict[str, object]],
    batch: list[TimelineItem],
    start_segment_index: int,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    now: datetime,
) -> tuple[int, int]:
    if overlaps_sink:
        overlaps.extend(
            _normalize_overlap_entry(SpeakerOverlapArtifact.model_validate(raw_ov), source=source)
            for raw_ov in overlaps_sink
        )
        overlaps_sink.clear()

    added = 0
    segment_index = start_segment_index

    if segments_sink:
        for raw_segment in segments_sink:
            segment = TranscriptSegmentArtifact.model_validate(raw_segment)
            item = _build_speech_timeline_item(
                segment,
                segment_index=segment_index,
                timeline_revision_id=timeline_revision_id,
                recording_id=recording_id,
                source=source,
                now=now,
            )
            segment_index += 1
            if item is not None:
                batch.append(item)
                added += 1
        segments_sink.clear()

    return segment_index, added


async def stream_transcript_into_timeline(
    chunks: AsyncIterator[bytes],
    *,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    flush_batch: Callable[[list[TimelineItem]], Awaitable[None]],
    now: datetime,
    batch_size: int = TIMELINE_IMPORT_BATCH_SIZE,
) -> TranscriptImportSummary:
    """Потоково разбирает ``transcript.json`` двумя параллельными push-корутинами ``ijson`` (``yajl2_c``).

    За один проход по сетевому потоку S3 одновременно извлекаются элементы ``segments.item``
    и таблица пересечений чанков ``speaker_overlaps.item``. По мере накопления ``batch_size``
    элементов буфер сбрасывается в БД, удерживая потребление памяти константным на многочасовых записях.
    """

    segments_sink = ijson.sendable_list()
    overlaps_sink = ijson.sendable_list()
    segments_coro = ijson.items_coro(segments_sink, "segments.item", use_float=True)
    overlaps_coro = ijson.items_coro(overlaps_sink, "speaker_overlaps.item", use_float=True)

    batch: list[TimelineItem] = []
    overlaps: list[dict[str, object]] = []
    segment_index = 0
    items_count = 0

    try:
        async for chunk in chunks:
            segments_coro.send(chunk)
            overlaps_coro.send(chunk)
            segment_index, added = _drain_transcript_sinks(
                segments_sink=segments_sink,
                overlaps_sink=overlaps_sink,
                overlaps=overlaps,
                batch=batch,
                start_segment_index=segment_index,
                timeline_revision_id=timeline_revision_id,
                recording_id=recording_id,
                source=source,
                now=now,
            )
            items_count += added

            while len(batch) >= batch_size:
                await flush_batch(batch[:batch_size])
                del batch[:batch_size]
    finally:
        segments_coro.close()
        overlaps_coro.close()

    _, added = _drain_transcript_sinks(
        segments_sink=segments_sink,
        overlaps_sink=overlaps_sink,
        overlaps=overlaps,
        batch=batch,
        start_segment_index=segment_index,
        timeline_revision_id=timeline_revision_id,
        recording_id=recording_id,
        source=source,
        now=now,
    )
    items_count += added
    if batch:
        await flush_batch(batch)

    return TranscriptImportSummary(items_count=items_count, speaker_overlaps=tuple(overlaps))


def _build_visual_timeline_item(
    obs: VisualObservationArtifact,
    *,
    line_index: int,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    now: datetime,
) -> TimelineItem | None:
    ocr_text = obs.ocr.text.strip() if obs.ocr is not None else ""
    vision_desc = obs.vision.description.strip() if obs.vision is not None else ""

    if not ocr_text and not vision_desc:
        return None

    parts: list[str] = []
    if vision_desc:
        parts.append(vision_desc)
    if ocr_text:
        parts.append(f"OCR: {ocr_text}" if vision_desc else ocr_text)

    frame_index = obs.frame_index if obs.frame_index is not None else line_index
    start_ms = obs.timestamp_ms + source.offset_ms

    payload: dict[str, object] = {
        "frame_index": frame_index,
        "reason": obs.reason,
    }
    if obs.frame_asset_id is not None:
        payload["frame_asset_id"] = str(obs.frame_asset_id)
    if obs.ocr is not None and ocr_text:
        payload["ocr"] = {
            "text": ocr_text,
            "width": obs.ocr.width,
            "height": obs.ocr.height,
            "lines_count": len(obs.ocr.lines),
        }
    if obs.vision is not None:
        payload["vision"] = {
            "kind": obs.vision.kind,
            "description": vision_desc,
            "observations": list(obs.vision.observations),
            "limitations": list(obs.vision.limitations),
        }

    return TimelineItem(
        timeline_revision_id=timeline_revision_id,
        recording_id=recording_id,
        source_id=source.id,
        kind=TimelineItemKind.VISUAL,
        start_ms=start_ms,
        end_ms=None,
        import_key=f"s{source.position}:visual:{frame_index}",
        speaker_key=None,
        text="\n".join(parts),
        payload=payload,
        created_at=now,
        updated_at=now,
    )


async def stream_visual_ndjson_into_timeline(
    chunks: AsyncIterator[bytes],
    *,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    flush_batch: Callable[[list[TimelineItem]], Awaitable[None]],
    now: datetime,
    batch_size: int = TIMELINE_IMPORT_BATCH_SIZE,
) -> int:
    """Потоково валидирует ``timeline.jsonl`` напрямую из ``bytes`` в Rust-ядре Pydantic (``jiter``)."""

    batch: list[TimelineItem] = []
    line_index = 0
    items_count = 0

    async for line in iter_ndjson_lines(chunks):
        obs = VisualObservationArtifact.model_validate_json(line)
        item = _build_visual_timeline_item(
            obs,
            line_index=line_index,
            timeline_revision_id=timeline_revision_id,
            recording_id=recording_id,
            source=source,
            now=now,
        )
        if item is not None:
            batch.append(item)
            items_count += 1

        line_index += 1
        if len(batch) >= batch_size:
            await flush_batch(batch)
            batch = []

    if batch:
        await flush_batch(batch)

    return items_count


__all__ = [
    "TIMELINE_IMPORT_BATCH_SIZE",
    "TranscriptImportSummary",
    "iter_ndjson_lines",
    "prefix_speaker_key",
    "stream_transcript_into_timeline",
    "stream_visual_ndjson_into_timeline",
]
