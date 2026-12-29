from temporalio.client import Client
from temporalio.worker import Worker

from src.infra.temporal.queues import PREPARATION_TASK_QUEUE

from .config import PreparationWorkerConfig
from .runtime import serve_workers


def create_preparation_worker(client: Client, *, config: PreparationWorkerConfig) -> Worker:
    from src.infra.temporal.activities import PREPARATION_ACTIVITIES
    from src.infra.temporal.workflows import RecordingPreparationWorkflow

    return Worker(
        client,
        task_queue=PREPARATION_TASK_QUEUE,
        workflows=[RecordingPreparationWorkflow],
        activities=list(PREPARATION_ACTIVITIES),
        max_concurrent_activities=config.max_concurrent_activities,
        max_concurrent_workflow_tasks=config.max_concurrent_workflow_tasks,
        graceful_shutdown_timeout=config.graceful_shutdown_timeout,
    )


async def run_preparation_worker(client: Client) -> None:
    from src.infra.temporal.dependencies.preparation import preparation_deps_scope

    config = PreparationWorkerConfig()

    async with preparation_deps_scope():
        await serve_workers(create_preparation_worker(client, config=config))


__all__ = ["create_preparation_worker", "run_preparation_worker"]
