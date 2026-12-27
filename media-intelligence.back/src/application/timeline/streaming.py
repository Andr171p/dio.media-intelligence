"""Потоковое чтение артефактов Media без загрузки файла целиком в память процесса."""

from typing import Any

import codecs
import json
from collections.abc import AsyncIterator

import ijson


class AsyncChunkReader:
    """Адаптер потока байтов Media к async-чтению, которое ожидает ijson."""

    def __init__(self, chunks: AsyncIterator[bytes]) -> None:
        self._chunks = chunks
        self._buffer = bytearray()
        self._exhausted = False

    async def read(self, size: int = -1) -> bytes:
        if size == 0:
            return b""

        while not self._exhausted and (size < 0 or len(self._buffer) < size):
            try:
                chunk = await anext(self._chunks)
            except StopAsyncIteration:
                self._exhausted = True
                break
            if chunk:
                self._buffer.extend(chunk)

        if size < 0:
            data = bytes(self._buffer)
            self._buffer.clear()
            return data

        data = bytes(self._buffer[:size])
        del self._buffer[:size]
        return data


async def iter_transcript_segments(chunks: AsyncIterator[bytes]) -> AsyncIterator[dict[str, Any]]:
    """Итерирует ``segments`` из ``transcript.json``, не удерживая слова в результате."""

    reader = AsyncChunkReader(chunks)
    async for segment in ijson.items_async(reader, "segments.item"):
        if isinstance(segment, dict):
            yield segment


async def iter_jsonl_objects(chunks: AsyncIterator[bytes]) -> AsyncIterator[dict[str, Any]]:
    """Читает ``timeline.jsonl`` построчно из потока байтов."""

    decoder = codecs.getincrementaldecoder("utf-8")()
    leftover = ""
    async for chunk in chunks:
        leftover += decoder.decode(chunk)
        while "\n" in leftover:
            line, leftover = leftover.split("\n", 1)
            payload = line.strip()
            if not payload:
                continue
            parsed = json.loads(payload)
            if isinstance(parsed, dict):
                yield parsed

    leftover += decoder.decode(b"", final=True)
    tail = leftover.strip()
    if tail:
        parsed = json.loads(tail)
        if isinstance(parsed, dict):
            yield parsed


__all__ = ["AsyncChunkReader", "iter_jsonl_objects", "iter_transcript_segments"]
