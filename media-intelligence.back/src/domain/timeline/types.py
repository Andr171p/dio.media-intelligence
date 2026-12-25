"""Статусы ревизии Timeline и типы её элементов."""

from enum import StrEnum


class TimelineRevisionStatus(StrEnum):
    """Состояние конкретной сборки Timeline."""

    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"
    LIVE = "live"


class TimelineItemKind(StrEnum):
    """Вид наблюдения на временной шкале."""

    SPEECH = "speech"
    VISUAL = "visual"
    GAP = "gap"
