from typing import Any

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import ijson
import orjson

from src.domain.recordings import RecordingSource
from src.domain.timeline import TimelineItem, TimelineItemKind

TIMELINE_IMPORT_BATCH_SIZE = 500


@dataclass(frozen=True, slots=True)
class TranscriptImportSummary:
    items_count: int
    speaker_overlaps: tuple[dict[str, object], ...]


def prefix_speaker_key(source_position: int, raw_speaker: str | None) -> str | None:
    return None if raw_speaker is None or not raw_speaker.strip() else f"s{source_position}:{raw_speaker.strip()}"


async def iter_ndjson_lines(chunks: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    """Потоково режет байтовый поток ``application/x-ndjson`` на непустые строки без загрузки файла в RAM."""

    buffer = bytearray()
    offset = 0

    async for chunk in chunks:
        if not chunk:
            continue

        buffer.extend(chunk)
        view = memoryview(buffer)

        while True:
            newline = buffer.find(b"\n", offset)
            if newline == -1:
                break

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


def _normalize_overlap_entry(raw: dict[str, Any], *, source: RecordingSource) -> dict[str, object]:
    left = prefix_speaker_key(source.position, str(raw.get("left_speaker") or ""))
    right = prefix_speaker_key(source.position, str(raw.get("right_speaker") or ""))
    zone_start = int(raw.get("zone_start_ms") or 0) + source.offset_ms
    zone_end = int(raw.get("zone_end_ms") or 0) + source.offset_ms
    return {
        "source_id": str(source.id),
        "source_position": source.position,
        "left_chunk_index": int(raw.get("left_chunk_index") or 0),
        "right_chunk_index": int(raw.get("right_chunk_index") or 0),
        "zone_start_ms": zone_start,
        "zone_end_ms": zone_end,
        "left_speaker": left,
        "right_speaker": right,
        "overlap_ms": int(raw.get("overlap_ms") or 0),
        "left_zone_ms": int(raw.get("left_zone_ms") or 0),
        "right_zone_ms": int(raw.get("right_zone_ms") or 0),
        "matched_words": int(raw.get("matched_words") or 0),
    }


def _normalize_transcript_words(raw_words: object, *, offset_ms: int) -> list[dict[str, object]]:
    if not isinstance(raw_words, list):
        return []

    normalized: list[dict[str, object]] = []

    for word in raw_words:
        if not isinstance(word, dict):
            continue

        word_text = str(word.get("text") or "").strip()
        if not word_text:
            continue

        word_start = int(word.get("started_ms") or 0) + offset_ms
        word_end = max(word_start, int(word.get("ended_ms") or 0) + offset_ms)

        entry: dict[str, object] = {"text": word_text, "start_ms": word_start, "end_ms": word_end}

        if (word_conf := word.get("confidence")) is not None:
            entry["confidence"] = float(word_conf)

        normalized.append(entry)

    return normalized


def _resolve_segment_bounds(
    raw: dict[str, Any],
    words: list[dict[str, object]],
    *,
    offset_ms: int,
) -> tuple[int, int | None]:
    raw_start, raw_end = raw.get("started_ms"), raw.get("ended_ms")

    if raw_start is not None:
        start_ms = max(0, int(raw_start) + offset_ms)
    elif words:
        start_ms = int(words[0]["start_ms"])  # type: ignore[call-overload]
    else:
        start_ms = offset_ms

    if raw_end is not None:
        end_ms: int | None = max(start_ms, int(raw_end) + offset_ms)
    elif words:
        end_ms = max(start_ms, int(words[-1]["end_ms"]))  # type: ignore[call-overload]
    else:
        end_ms = None

    return start_ms, end_ms


def _build_speech_timeline_item(
    raw: dict[str, Any],
    *,
    segment_index: int,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    now: datetime,
) -> TimelineItem | None:
    text = str(raw.get("text") or "").strip()
    if not text:
        return None

    normalized_words = _normalize_transcript_words(raw.get("words"), offset_ms=source.offset_ms)
    start_ms, end_ms = _resolve_segment_bounds(raw, normalized_words, offset_ms=source.offset_ms)

    segment_id = str(raw.get("id") or segment_index)
    payload: dict[str, object] = {"segment_id": segment_id}

    if (conf := raw.get("confidence")) is not None:
        payload["confidence"] = float(conf)
    if normalized_words:
        payload["words"] = normalized_words

    raw_speaker = raw.get("speaker")
    speaker_key = prefix_speaker_key(source.position, str(raw_speaker) if raw_speaker is not None else None)
    import_key = f"s{source.position}:speech:{segment_index}:{segment_id}"

    return TimelineItem(
        timeline_revision_id=timeline_revision_id,
        recording_id=recording_id,
        source_id=source.id,
        kind=TimelineItemKind.SPEECH,
        start_ms=start_ms,
        end_ms=end_ms,
        import_key=import_key,
        speaker_key=speaker_key,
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
            _normalize_overlap_entry(raw_ov, source=source) for raw_ov in overlaps_sink if isinstance(raw_ov, dict)
        )
        overlaps_sink.clear()

    added = 0
    segment_index = start_segment_index

    if segments_sink:
        for raw_segment in segments_sink:
            if not isinstance(raw_segment, dict):
                continue

            item = _build_speech_timeline_item(
                raw_segment,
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
    """Потоково разбирает ``transcript.json`` через ``ijson`` без загрузки всего JSON в память."""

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

    return TranscriptImportSummary(
        items_count=items_count,
        speaker_overlaps=tuple(overlaps),
    )


def _build_visual_timeline_item(
    raw: dict[str, Any],
    *,
    line_index: int,
    timeline_revision_id: UUID,
    recording_id: UUID,
    source: RecordingSource,
    now: datetime,
) -> TimelineItem | None:
    ocr = raw.get("ocr") if isinstance(raw.get("ocr"), dict) else None
    vision = raw.get("vision") if isinstance(raw.get("vision"), dict) else None

    ocr_text = str(ocr.get("text") or "").strip() if ocr is not None else ""
    vision_desc = str(vision.get("description") or "").strip() if vision is not None else ""

    if not ocr_text and not vision_desc:
        return None

    parts: list[str] = []
    if vision_desc:
        parts.append(vision_desc)
    if ocr_text:
        parts.append(f"OCR: {ocr_text}" if vision_desc else ocr_text)

    raw_frame_idx = raw.get("frame_index")
    frame_index = int(raw_frame_idx) if raw_frame_idx is not None else line_index
    start_ms = max(0, int(raw.get("timestamp_ms") or 0) + source.offset_ms)

    payload: dict[str, object] = {
        "frame_index": frame_index,
        "reason": raw.get("reason"),
    }
    if (frame_asset_id := raw.get("frame_asset_id")) is not None:
        payload["frame_asset_id"] = str(frame_asset_id)
    if ocr is not None and ocr_text:
        payload["ocr"] = {
            "text": ocr_text,
            "width": ocr.get("width"),
            "height": ocr.get("height"),
            "lines_count": len(ocr.get("lines") or ()),
        }
    if vision is not None:
        payload["vision"] = {
            "kind": vision.get("kind"),
            "description": vision_desc,
            "observations": list(vision.get("observations") or ()),
            "limitations": list(vision.get("limitations") or ()),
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
    """Потоково разбирает ``timeline.jsonl`` (NDJSON) наблюдений кадров ``video_analysis``."""

    batch: list[TimelineItem] = []
    line_index = 0
    items_count = 0

    async for line in iter_ndjson_lines(chunks):
        raw = orjson.loads(line)
        if isinstance(raw, dict):
            item = _build_visual_timeline_item(
                raw,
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
