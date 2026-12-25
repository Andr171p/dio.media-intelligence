"""Доменные ошибки Timeline."""

from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidTimelineStateError(InvalidStateError):
    """Операция недопустима в текущем статусе ревизии Timeline."""


class TimelineInvariantError(InvariantViolationError):
    """Нарушен инвариант ревизии, элемента или правки расшифровки."""
