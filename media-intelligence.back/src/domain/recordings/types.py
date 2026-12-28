from enum import StrEnum

from src.domain.types import EffortTier


class RecordingStatus(StrEnum):
    DRAFT = "draft"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    PARTIAL = "partial"
    FAILED = "failed"

    @property
    def is_terminal(self) -> bool:
        return self in {self.READY, self.PARTIAL, self.FAILED}

    @property
    def is_usable(self) -> bool:
        """Готова ли запись для просмотра, субтитров и запуска анализа."""

        return self in {self.READY, self.PARTIAL}


class SourceOrigin(StrEnum):
    UPLOAD = "upload"
    CATALOG = "catalog"
    CONNECTOR = "connector"


class CaptureMode(StrEnum):
    """Режим захвата источника: готовый файл (``BATCH``) или потоковая запись (``LIVE``)."""

    BATCH = "batch"
    LIVE = "live"


class PreparationStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_terminal(self) -> bool:
        return self in {self.SUCCEEDED, self.FAILED, self.CANCELLED}


class PreparationStage(StrEnum):
    QUEUED = "queued"
    PLANNING = "planning"
    PROCESSING_MEDIA = "processing_media"
    IMPORTING_TIMELINE = "importing_timeline"
    BUILDING_SUBTITLES = "building_subtitles"
    BUILDING_CHAPTERS = "building_chapters"
    RESOLVING_SPEAKERS = "resolving_speakers"
    COMPLETED = "completed"
    FAILED = "failed"


__all__ = [
    "CaptureMode",
    "EffortTier",
    "PreparationStage",
    "PreparationStatus",
    "RecordingStatus",
    "SourceOrigin",
]
