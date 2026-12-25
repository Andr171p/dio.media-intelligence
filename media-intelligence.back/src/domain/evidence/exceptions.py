"""Доменные ошибки доказательств."""

from ddf.domain.exceptions import InvariantViolationError


class EvidenceInvariantError(InvariantViolationError):
    """Нарушен инвариант доказательства."""
