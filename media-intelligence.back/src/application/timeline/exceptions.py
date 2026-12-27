"""Прикладные ошибки чтения и импорта Timeline."""

from http import HTTPStatus
from uuid import UUID

from ddf.application.exceptions import ApplicationError


class TimelineNotReadyError(ApplicationError):
    """Окно Timeline нельзя отдать, пока нет опубликованной ревизии."""

    status_code = HTTPStatus.CONFLICT
    error_code = "timeline_not_ready"

    def __init__(self, recording_id: UUID) -> None:
        self.recording_id = recording_id
        super().__init__(f"Recording {recording_id!r} does not have a ready Timeline.")


class TimelineImportError(ApplicationError):
    """Импорт артефактов Media в Timeline завершился жёсткой ошибкой."""

    status_code = HTTPStatus.CONFLICT
    error_code = "timeline_import_failed"

    def __init__(self, recording_id: UUID, *, reason: str) -> None:
        self.recording_id = recording_id
        super().__init__(f"Timeline import for recording {recording_id!r} failed: {reason}")


__all__ = ["TimelineImportError", "TimelineNotReadyError"]
