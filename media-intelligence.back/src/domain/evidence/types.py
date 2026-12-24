from enum import StrEnum


class EvidenceKind(StrEnum):
    TRANSCRIPT = "transcript"
    FRAME = "frame"
    AUDIO_RANGE = "audio_range"
    VIDEO_RANGE = "video_range"
    OCR = "ocr"
    VISUAL_OBSERVATION = "visual_observation"
