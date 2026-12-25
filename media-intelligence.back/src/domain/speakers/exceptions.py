"""Доменные ошибки разрешения спикеров."""

from ddf.domain.exceptions import InvariantViolationError


class SpeakerInvariantError(InvariantViolationError):
    """Нарушен инвариант участника, дорожки или привязки."""
