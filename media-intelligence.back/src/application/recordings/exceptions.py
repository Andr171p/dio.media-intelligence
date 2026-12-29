from http import HTTPStatus

from ddf.application.exceptions import ApplicationError


class MediaAssetNotReadyError(ApplicationError):
    status_code = HTTPStatus.CONFLICT
    error_code = "media_asset_not_ready"


__all__ = ["MediaAssetNotReadyError"]
