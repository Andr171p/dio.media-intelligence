from enum import StrEnum


class SubtitleTrackKind(StrEnum):
    ORIGINAL = "original"
    TRANSLATED = "translated"


class SubtitleTrackStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"

    @property
    def is_terminal(self) -> bool:
        return self in {self.READY, self.FAILED}
