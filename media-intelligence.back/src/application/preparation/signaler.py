from typing import Literal, Protocol, cast

from contextvars import ContextVar, Token
from uuid import UUID

from werkzeug.local import LocalProxy

type MediaJobTerminalStatus = Literal["succeeded", "failed", "cancelled"]


class PreparationSignaler(Protocol):
    async def notify_media_job_finished(
        self,
        preparation_id: UUID,
        *,
        job_id: UUID,
        asset_id: UUID,
        operation: str,
        status: MediaJobTerminalStatus,
        failure_code: str | None = None,
    ) -> None:
        """Отправляет сигнал в оркестратор подготовки о завершении задачи в ``dio.media.srv``."""


_preparation_signaler_var: ContextVar[PreparationSignaler] = ContextVar("preparation_signaler")

preparation_signaler: PreparationSignaler = cast(
    PreparationSignaler,
    LocalProxy(
        _preparation_signaler_var,
        unbound_message="PreparationSignaler is not initialized.",
    ),
)


def bind_preparation_signaler(signaler: PreparationSignaler) -> Token[PreparationSignaler]:
    return _preparation_signaler_var.set(signaler)


__all__ = [
    "MediaJobTerminalStatus",
    "PreparationSignaler",
    "bind_preparation_signaler",
    "preparation_signaler",
]
