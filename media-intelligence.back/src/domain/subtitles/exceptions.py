from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidSubtitleStateError(InvalidStateError):
    ...


class SubtitleInvariantError(InvariantViolationError):
    ...
