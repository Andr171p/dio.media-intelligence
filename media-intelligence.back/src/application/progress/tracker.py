from typing import Protocol

from contextvars import ContextVar, Token
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from werkzeug.local import LocalProxy


class SubtaskProgress(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    status: str
    completed: int | None = None
    total: int | None = None


class ProgressSnapshot(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    entity_type: str
    entity_id: UUID
    status: str
    stage: str
    percent: int = Field(ge=0, le=100)
    message: str
    subtasks: dict[str, SubtaskProgress] = Field(default_factory=dict)
    updated_at: AwareDatetime


class ProgressTracker(Protocol):
    async def get(self, event_type: str, entity_id: UUID) -> ProgressSnapshot | None: ...

    async def publish(self, snapshot: ProgressSnapshot) -> None:
        """Сначала обновляет снимок в ``RedisCache``, затем рассылает в комнату ``ddf.realtime``."""


_progress_tracker_var: ContextVar[ProgressTracker] = ContextVar("progress_tracker")

progress_tracker: ProgressTracker = LocalProxy(
    _progress_tracker_var,
    unbound_message="ProgressTracker is not initialized.",
)


def bind_progress_tracker(tracker: ProgressTracker) -> Token[ProgressTracker]:
    return _progress_tracker_var.set(tracker)


__all__ = ["ProgressTracker", "bind_progress_tracker", "progress_tracker"]
