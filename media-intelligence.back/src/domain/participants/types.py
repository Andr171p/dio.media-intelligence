from enum import StrEnum


class ParticipantPresence(StrEnum):
    """Тип присутствия человека в контексте записи:

    - ``ATTENDEE`` — фактически присутствовал на встрече (включая молчаливых участников на плитках ВКС);
    - ``MENTIONED_ONLY`` — не присутствовал, но упоминался в разговоре или документах на экране.
    """

    ATTENDEE = "attendee"
    MENTIONED_ONLY = "mentioned_only"


class ParticipantOrigin(StrEnum):
    AUTOMATIC = "automatic"
    USER = "user"
    CONNECTOR = "connector"


class ConfidenceLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
