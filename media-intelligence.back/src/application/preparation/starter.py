"""Запуск Temporal workflow подготовки. Application не знает клиент Temporal."""

from typing import Protocol

from uuid import UUID


class PreparationWorkflowStarter(Protocol):
    async def start_preparation(self, recording_id: UUID, *, workflow_id: str) -> None: ...


__all__ = ["PreparationWorkflowStarter"]
