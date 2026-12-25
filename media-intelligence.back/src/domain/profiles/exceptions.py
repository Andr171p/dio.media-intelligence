"""Доменные ошибки профиля анализа."""

from ddf.domain.exceptions import InvalidStateError


class InvalidProfileStateError(InvalidStateError):
    """Операция недопустима в текущем состоянии профиля."""
