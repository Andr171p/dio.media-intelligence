from enum import StrEnum


class ParticipantPresence(StrEnum):
    """Тип присутствия участника на записи:

    - ``ATTENDEE`` - фактически был на записи, даже если ничего не сказал;
    - ``MENTIONED_ONLY`` - только упоминался в разговоре.
    """

    ATTENDEE = "attendee"
    MENTIONED_ONLY = "mentioned_only"


class ParticipantOrigin(StrEnum):
    """Авто-матчинг участников:

    - ``AUTOMATIC`` - автоматический матчинг системой;
    - ``USER`` - ручной ввод пользователя;
    - ``CONNECTOR`` - получен из внешних доверенных источников.
    """

    AUTOMATIC = "automatic"
    USER = "user"
    CONNECTOR = "connector"


class ConfidenceLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
