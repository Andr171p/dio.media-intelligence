from http import HTTPStatus

from ddf.application.exceptions import ApplicationError


class InvalidTimelineCursorError(ApplicationError):
    status_code = HTTPStatus.BAD_REQUEST
    error_code = "invalid_pagination_cursor"


__all__ = ["InvalidTimelineCursorError"]
