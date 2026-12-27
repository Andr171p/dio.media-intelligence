"""Прикладные ошибки запуска и выполнения подготовки записи."""

from http import HTTPStatus
from uuid import UUID

from ddf.application.exceptions import ApplicationError


class PreparationTemporalUnavailableError(ApplicationError):
    """Подготовку нельзя запустить, пока Temporal недоступен."""

    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    error_code = "preparation_unavailable"

    def __init__(
        self,
        message: str = "Preparation workflow cannot be started because Temporal is unavailable.",
    ) -> None:
        super().__init__(message)


class PreparationFailedError(ApplicationError):
    """Жёсткий сбой подготовки, после которого запись переводится в failed."""

    status_code = HTTPStatus.CONFLICT
    error_code = "preparation_failed"

    def __init__(self, recording_id: UUID, *, reason: str) -> None:
        self.recording_id = recording_id
        super().__init__(f"Preparation of recording {recording_id!r} failed: {reason}")


class UnsupportedPreparationSourceError(ApplicationError):
    """Источник нельзя подготовить: нет типа содержимого или он не audio/video."""

    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    error_code = "unsupported_preparation_source"

    def __init__(self, source_id: UUID, *, content_type: str | None) -> None:
        self.source_id = source_id
        super().__init__(f"Source {source_id!r} cannot be prepared for content type {content_type!r}.")


__all__ = [
    "PreparationFailedError",
    "PreparationTemporalUnavailableError",
    "UnsupportedPreparationSourceError",
]
