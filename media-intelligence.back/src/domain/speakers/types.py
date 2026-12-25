"""Классификаторы разрешения спикеров."""

from enum import StrEnum


class ParticipantOrigin(StrEnum):
    """Как участник появился в составе записи."""

    AUTOMATIC = "automatic"
    USER = "user"


class MentionKind(StrEnum):
    """Откуда взято упоминание человека."""

    SPEECH = "speech"
    FRAME = "frame"
    METADATA = "metadata"
    USER = "user"


class BindingConfidence(StrEnum):
    """Насколько надёжно авторство реплики или дорожки."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
