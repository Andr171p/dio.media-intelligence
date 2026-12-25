"""Виды доказательств. Каждый вид требует своего способа извлечения и проверки."""

from enum import StrEnum


class EvidenceKind(StrEnum):
    """Тип проверяемого источника."""

    TRANSCRIPT = "transcript"
    FRAME = "frame"
    AUDIO_RANGE = "audio_range"
    VIDEO_RANGE = "video_range"
    OCR = "ocr"
    VISUAL_OBSERVATION = "visual_observation"
