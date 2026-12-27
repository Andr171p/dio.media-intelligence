"""Детерминированный workflow подготовки записи: Media jobs, Timeline и первый проход спикеров."""

import asyncio
from datetime import timedelta
from uuid import UUID

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
    from src.application.preparation.dtos import PreparationPlan, PreparationPollResult
    from src.infra.temporal.activities import preparation as activities

_ACTIVITY_RETRY = RetryPolicy(
    initial_interval=timedelta(seconds=1),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(seconds=20),
    maximum_attempts=5,
)
_JOB_POLL_INTERVAL = timedelta(seconds=3)
_JOB_WAIT_TIMEOUT = timedelta(hours=2)
_SHORT_TIMEOUT = timedelta(seconds=30)
_IMPORT_TIMEOUT = timedelta(minutes=30)


def _failure_reason(error: BaseException) -> str:
    if isinstance(error, ActivityError) and isinstance(error.cause, ApplicationError) and error.cause.message:
        return error.cause.message
    if isinstance(error, ApplicationError) and error.message:
        return error.message
    return str(error)


@workflow.defn
class RecordingPreparationWorkflow:
    """Готовит запись: ждёт Media, импортирует Timeline и публикует первый снимок спикеров."""

    @workflow.run
    async def run(self, recording_id: UUID) -> None:
        snapshot = await workflow.execute_activity(
            activities.inspect_preparation,
            recording_id,
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        if snapshot.get("ready") or snapshot.get("failed"):
            return

        try:
            await self._prepare(recording_id)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            await workflow.execute_activity(
                activities.fail_preparation_run,
                args=[recording_id, _failure_reason(error)],
                start_to_close_timeout=_SHORT_TIMEOUT,
                retry_policy=_ACTIVITY_RETRY,
            )
            raise

    async def _prepare(self, recording_id: UUID) -> None:
        await workflow.execute_activity(
            activities.mark_preparation_stage,
            args=[recording_id, "planning"],
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        plan = await workflow.execute_activity(
            activities.load_preparation_plan,
            recording_id,
            result_type=PreparationPlan,
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )

        await workflow.execute_activity(
            activities.mark_preparation_stage,
            args=[recording_id, "processing_media"],
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        for source in plan.sources:
            await self._process_source(recording_id, source.source_id)

        await workflow.execute_activity(
            activities.mark_preparation_stage,
            args=[recording_id, "importing_timeline"],
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        await workflow.execute_activity(
            activities.begin_timeline_import,
            recording_id,
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        for source in plan.sources:
            await workflow.execute_activity(
                activities.import_source_artifacts,
                args=[recording_id, source.source_id],
                start_to_close_timeout=_IMPORT_TIMEOUT,
                heartbeat_timeout=timedelta(minutes=2),
                retry_policy=_ACTIVITY_RETRY,
            )
        await workflow.execute_activity(
            activities.publish_timeline_revision,
            recording_id,
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )

        await workflow.execute_activity(
            activities.mark_preparation_stage,
            args=[recording_id, "resolving_speakers"],
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )
        await workflow.execute_activity(
            activities.resolve_speakers,
            recording_id,
            start_to_close_timeout=timedelta(minutes=10),
            retry_policy=_ACTIVITY_RETRY,
        )
        await workflow.execute_activity(
            activities.complete_preparation_run,
            recording_id,
            start_to_close_timeout=_SHORT_TIMEOUT,
            retry_policy=_ACTIVITY_RETRY,
        )

    async def _process_source(self, recording_id: UUID, source_id: UUID) -> None:
        poll = await workflow.execute_activity(
            activities.ensure_source_processing_job,
            args=[recording_id, source_id],
            result_type=PreparationPollResult,
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=_ACTIVITY_RETRY,
        )
        deadline = workflow.now() + _JOB_WAIT_TIMEOUT
        while not poll.terminal:
            if workflow.now() >= deadline:
                raise ApplicationError("Media processing job timed out.", type="PreparationTimeout", non_retryable=True)
            await workflow.sleep(_JOB_POLL_INTERVAL)
            poll = await workflow.execute_activity(
                activities.poll_source_processing_job,
                args=[recording_id, source_id],
                result_type=PreparationPollResult,
                start_to_close_timeout=_SHORT_TIMEOUT,
                retry_policy=_ACTIVITY_RETRY,
            )

        if not poll.succeeded:
            raise ApplicationError(
                f"Media processing job {poll.job_id} finished with status {poll.status!r}.",
                type="PreparationJobFailed",
                non_retryable=True,
            )

        await workflow.execute_activity(
            activities.apply_source_job_result,
            args=[recording_id, source_id],
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=_ACTIVITY_RETRY,
        )
