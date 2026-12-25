"""Статусы вывода и отношения к доказательствам."""

from enum import StrEnum


class FindingStatus(StrEnum):
    """Результат проверки вывода."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"


class EvidenceRelation(StrEnum):
    """Как доказательство относится к выводу."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONTEXT = "context"
