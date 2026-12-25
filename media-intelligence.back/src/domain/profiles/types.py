"""Статусы черновика профиля анализа."""

from enum import StrEnum


class ProfileDraftStatus(StrEnum):
    """Жизненный цикл черновика до публикации неизменяемой версии."""

    DRAFT = "draft"
    VALIDATED = "validated"
    PREVIEWED = "previewed"
