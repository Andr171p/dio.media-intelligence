from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, PositiveInt
from pydantic.alias_generators import to_camel


class IncomingEnvelope[PayloadT: BaseModel](BaseModel):
    """Типизированный конверт входящего интеграционного события шины ``dios.events``."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, alias_generator=to_camel)

    event_id: UUID
    event_type: str
    version: PositiveInt = 1
    producer: str
    occurred_on: AwareDatetime
    correlation_id: str | None = None
    payload: PayloadT


__all__ = ["IncomingEnvelope"]
