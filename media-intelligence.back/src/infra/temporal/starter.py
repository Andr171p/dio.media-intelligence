"""Запуск ``RecordingPreparationWorkflow`` из HTTP-команды."""

from uuid import UUID

from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy

from src.application.preparation.starter import PreparationWorkflowStarter

from .queues import PREPARATION_TASK_QUEUE
from .workflows.preparation import RecordingPreparationWorkflow


class TemporalPreparationWorkflowStarter(PreparationWorkflowStarter):
    """Стартер Temporal: идентификатор workflow включает версию записи после start_preparation."""

    def __init__(self, client: Client) -> None:
        self._client = client

    async def start_preparation(self, recording_id: UUID, *, workflow_id: str) -> None:
        await self._client.start_workflow(
            RecordingPreparationWorkflow.run,
            recording_id,
            id=workflow_id,
            task_queue=PREPARATION_TASK_QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE,
        )


__all__ = ["TemporalPreparationWorkflowStarter"]
