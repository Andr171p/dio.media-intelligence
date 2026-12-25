"""Статусы и классификаторы записи и её источников."""

from enum import StrEnum


class RecordingStatus(StrEnum):
    """Жизненный цикл подготовки логической записи."""

    DRAFT = "draft"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    PARTIAL = "partial"
    FAILED = "failed"

    @property
    def is_terminal(self) -> bool:
        return self in {self.READY, self.PARTIAL, self.FAILED}


class SourceOrigin(StrEnum):
    """Откуда появился исходный материал записи."""

    UPLOAD = "upload"
    CATALOG = "catalog"
    CONNECTOR = "connector"


class CaptureMode(StrEnum):
    """Режим захвата источника: готовый файл или будущий поток."""

    BATCH = "batch"
    LIVE = "live"
