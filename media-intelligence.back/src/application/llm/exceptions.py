from http import HTTPStatus

from ddf.application.exceptions import ApplicationError


class LlmUnavailableError(ApplicationError):
    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    error_code = "llm_unavailable"


class LlmStructuredOutputError(ApplicationError):
    status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    error_code = "llm_structured_output_error"


__all__ = ["LlmStructuredOutputError", "LlmUnavailableError"]
