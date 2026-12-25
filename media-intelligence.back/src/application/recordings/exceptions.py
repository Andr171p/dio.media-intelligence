"""Прикладные ошибки работы с записью и её источниками."""

from http import HTTPStatus
from uuid import UUID

from ddf.application.exceptions import ApplicationError


class AssetNotReadyError(ApplicationError):
    """Источник нельзя прикрепить, пока Media не опубликовала Asset."""

    status_code = HTTPStatus.CONFLICT
    error_code = "asset_not_ready"

    def __init__(self, asset_id: UUID, *, status: str) -> None:
        self.asset_id = asset_id
        super().__init__(f"Asset {asset_id!r} is not ready (current status: {status!r}).")


class UnsupportedAssetContentError(ApplicationError):
    """К записи можно прикрепить только аудио или видео."""

    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    error_code = "unsupported_asset_content"

    def __init__(self, asset_id: UUID, *, content_type: str | None) -> None:
        self.asset_id = asset_id
        super().__init__(f"Asset {asset_id!r} has unsupported content type {content_type!r}.")
