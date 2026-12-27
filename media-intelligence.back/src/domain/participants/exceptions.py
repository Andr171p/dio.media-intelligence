from ddf.domain.exceptions import InvalidStateError, InvariantViolationError


class InvalidParticipantStateError(InvalidStateError): ...


class ParticipantInvariantError(InvariantViolationError): ...
