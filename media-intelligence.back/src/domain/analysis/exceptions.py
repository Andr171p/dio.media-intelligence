from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidAnalysisStateError(InvalidStateError):
    ...


class AnalysisInvariantError(InvariantViolationError):
    ...
