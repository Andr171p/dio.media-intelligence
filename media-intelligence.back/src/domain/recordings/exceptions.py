from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidRecordingStateError(InvalidStateError):
    ...


class RecordingInvariantError(InvariantViolationError):
    ...
