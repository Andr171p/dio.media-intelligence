"""Запуск Temporal worker подготовки записей."""

import asyncio
import logging

from temporalio.worker import Worker

from src.infra.temporal.activities import preparation as activities
from src.infra.temporal.client import connect
from src.infra.temporal.config import TemporalConfig
from src.infra.temporal.queues import PREPARATION_TASK_QUEUE
from src.infra.temporal.runtime import close_runtime, init_runtime
from src.infra.temporal.workflows.preparation import RecordingPreparationWorkflow

logger = logging.getLogger(__name__)


async def run_preparation_worker() -> None:
    """Подключает Temporal, поднимает зависимости и слушает очередь ``mi.preparation``."""

    init_runtime()
    config = TemporalConfig()
    client = await connect(config)
    worker = Worker(
        client,
        task_queue=PREPARATION_TASK_QUEUE,
        workflows=[RecordingPreparationWorkflow],
        activities=[
            activities.inspect_preparation,
            activities.mark_preparation_stage,
            activities.load_preparation_plan,
            activities.ensure_source_processing_job,
            activities.poll_source_processing_job,
            activities.apply_source_job_result,
            activities.begin_timeline_import,
            activities.import_source_artifacts,
            activities.publish_timeline_revision,
            activities.resolve_speakers,
            activities.complete_preparation_run,
            activities.fail_preparation_run,
        ],
        max_concurrent_activities=config.max_concurrent_activities,
        graceful_shutdown_timeout=config.graceful_shutdown_timeout,
    )
    logger.info("Preparation worker started on queue %s", PREPARATION_TASK_QUEUE)
    try:
        await worker.run()
    finally:
        await close_runtime()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_preparation_worker())


if __name__ == "__main__":
    main()
