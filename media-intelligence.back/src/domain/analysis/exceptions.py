"""Доменные ошибки запуска анализа."""

from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidAnalysisStateError(InvalidStateError):
    """Операция недопустима в текущем статусе анализа."""


class AnalysisInvariantError(InvariantViolationError):
    """Нарушен инвариант запуска анализа или его входного снимка."""
