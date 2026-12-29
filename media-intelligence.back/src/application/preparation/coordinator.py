from typing import Literal, Protocol, cast

from contextvars import ContextVar, Token
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from werkzeug.local import LocalProxy

type MediaJobTerminalStatus = Literal["succeeded", "failed", "cancelled"]


class MediaJobSettledDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    job_id: UUID
    asset_id: UUID
    operation: str
    status: MediaJobTerminalStatus
    failure_code: str | None = None


class PreparationCoordinator(Protocol):
    async def on_media_job_settled(
        self,
        preparation_id: UUID,
        event: MediaJobSettledDTO,
    ) -> None:
        """Доставляет в активный координатор подготовки факт завершения задачи в ``dio.media.srv``."""


_preparation_coordinator_var: ContextVar[PreparationCoordinator] = ContextVar("preparation_coordinator")

preparation_coordinator: PreparationCoordinator = cast(
    PreparationCoordinator,
    LocalProxy(
        _preparation_coordinator_var,
        unbound_message="PreparationCoordinator is not initialized.",
    ),
)


def bind_preparation_coordinator(coordinator: PreparationCoordinator) -> Token[PreparationCoordinator]:
    return _preparation_coordinator_var.set(coordinator)


__all__ = [
    "MediaJobSettledDTO",
    "MediaJobTerminalStatus",
    "PreparationCoordinator",
    "bind_preparation_coordinator",
    "preparation_coordinator",
]
