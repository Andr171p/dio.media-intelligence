from typing import Protocol, cast

from contextvars import ContextVar, Token
from uuid import UUID

from werkzeug.local import LocalProxy

from .dtos import ProgressSnapshot, SubtaskProgress


class ProgressTracker(Protocol):
    async def get(self, entity_type: str, entity_id: UUID) -> ProgressSnapshot | None: ...

    async def publish(self, snapshot: ProgressSnapshot) -> None:
        """Сначала обновляет снимок в кэше, затем рассылает событие в комнату ``ddf.realtime``."""


_progress_tracker_var: ContextVar[ProgressTracker] = ContextVar("progress_tracker")

progress_tracker: ProgressTracker = cast(
    ProgressTracker,
    LocalProxy(
        _progress_tracker_var,
        unbound_message="ProgressTracker is not initialized.",
    ),
)


def bind_progress_tracker(tracker: ProgressTracker) -> Token[ProgressTracker]:
    return _progress_tracker_var.set(tracker)


__all__ = [
    "ProgressSnapshot",
    "ProgressTracker",
    "SubtaskProgress",
    "bind_progress_tracker",
    "progress_tracker",
]
