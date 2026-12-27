from enum import StrEnum


class TimelineRevisionStatus(StrEnum):
    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"
    LIVE = "live"


class TimelineItemKind(StrEnum):
    """Вид наблюдения на временной шкале."""

    SPEECH = "speech"
    VISUAL = "visual"
    GAP = "gap"
