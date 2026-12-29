from enum import StrEnum


class EvidenceKind(StrEnum):
    TRANSCRIPT_QUOTE = "transcript_quote"
    FRAME = "frame"
    OCR_REGION = "ocr_region"
    VISUAL_OBSERVATION = "visual_observation"
    MEDIA_RANGE = "media_range"
