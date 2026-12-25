"""Доменные ошибки записи и её источников."""

from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidRecordingStateError(InvalidStateError):
    """Операция недопустима в текущем статусе записи."""


class RecordingInvariantError(InvariantViolationError):
    """Нарушен инвариант записи или её источника."""
