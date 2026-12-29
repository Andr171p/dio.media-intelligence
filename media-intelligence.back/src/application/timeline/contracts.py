from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt


class TranscriptWordArtifact(BaseModel):
    """Слово с тайм-кодами внутри артефакта ``transcript.json`` из ``dio.media.srv``."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    text: str = ""
    started_ms: NonNegativeInt = 0
    ended_ms: NonNegativeInt = 0
    confidence: float | None = None


class TranscriptSegmentArtifact(BaseModel):
    """Речевой сегмент внутри артефакта ``transcript.json``."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    id: str | int = ""
    speaker: str | None = None
    text: str = ""
    started_ms: NonNegativeInt | None = None
    ended_ms: NonNegativeInt | None = None
    confidence: float | None = None
    words: tuple[TranscriptWordArtifact, ...] = ()


class SpeakerOverlapArtifact(BaseModel):
    """Статистика пересечения локальных спикеров на стыке аудио-чанков."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    left_chunk_index: NonNegativeInt = 0
    right_chunk_index: NonNegativeInt = 0
    zone_start_ms: NonNegativeInt = 0
    zone_end_ms: NonNegativeInt = 0
    left_speaker: str = ""
    right_speaker: str = ""
    overlap_ms: NonNegativeInt = 0
    left_zone_ms: NonNegativeInt = 0
    right_zone_ms: NonNegativeInt = 0
    matched_words: NonNegativeInt = 0


class VisualOcrArtifact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    text: str = ""
    width: PositiveInt | None = None
    height: PositiveInt | None = None
    lines: tuple[object, ...] = ()


class VisualVisionArtifact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    kind: str | None = None
    description: str = ""
    observations: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()


class VisualObservationArtifact(BaseModel):
    """Одна строка NDJSON-артефакта ``timeline.jsonl`` операции ``video_analysis``."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    frame_index: NonNegativeInt | None = None
    timestamp_ms: NonNegativeInt = 0
    reason: str | None = None
    frame_asset_id: UUID | None = None
    ocr: VisualOcrArtifact | None = None
    vision: VisualVisionArtifact | None = None


class TimedWordPayload(BaseModel):
    """Нормализованное слово в глобальной шкале ``TimelineItem.payload``."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    text: str
    start_ms: NonNegativeInt
    end_ms: NonNegativeInt
    confidence: float | None = None


class SpeechItemPayload(BaseModel):
    """Типизированный контракт ``TimelineItem.payload`` для ``TimelineItemKind.SPEECH``."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    segment_id: str = ""
    confidence: float | None = None
    words: tuple[TimedWordPayload, ...] = Field(default=())


__all__ = [
    "SpeakerOverlapArtifact",
    "SpeechItemPayload",
    "TimedWordPayload",
    "TranscriptSegmentArtifact",
    "TranscriptWordArtifact",
    "VisualObservationArtifact",
    "VisualOcrArtifact",
    "VisualVisionArtifact",
]
