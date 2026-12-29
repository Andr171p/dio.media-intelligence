from datetime import timedelta
from uuid import UUID

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from src.infra.temporal.activities.preparation import (
        build_preparation_chapters,
        build_preparation_subtitles,
        complete_preparation_activity,
        fail_preparation_activity,
        import_preparation_timeline,
        reconcile_preparation_media_jobs,
        start_preparation_media_jobs,
    )
    from src.infra.temporal.contracts import (
        BuildChaptersActivityInput,
        BuildSubtitlesActivityInput,
        FailPreparationActivityInput,
        MediaJobSignal,
        PreparationWorkflowInput,
    )

_DEFAULT_RETRY = RetryPolicy(
    initial_interval=timedelta(seconds=2),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(seconds=30),
    maximum_attempts=4,
)

_RECONCILE_POLL_INTERVAL = timedelta(seconds=60)


@workflow.defn(name="mi.recording.preparation")
class RecordingPreparationWorkflow:
    def __init__(self) -> None:
        self._finished_job_ids: set[UUID] = set()

    @workflow.signal
    def media_job_finished(self, signal: MediaJobSignal) -> None:
        self._finished_job_ids.add(signal.job_id)

    @workflow.run
    async def run(self, params: PreparationWorkflowInput) -> None:
        try:
            dispatched = await workflow.execute_activity(
                start_preparation_media_jobs,
                params,
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=_DEFAULT_RETRY,
            )

            for job in dispatched:
                if job.is_terminal:
                    self._finished_job_ids.add(job.job_id)

            all_job_ids = {job.job_id for job in dispatched}

            while all_job_ids - self._finished_job_ids:
                try:
                    await workflow.wait_condition(
                        lambda: not (all_job_ids - self._finished_job_ids),
                        timeout=_RECONCILE_POLL_INTERVAL,
                    )
                except TimeoutError:
                    reconciled = await workflow.execute_activity(
                        reconcile_preparation_media_jobs,
                        params,
                        start_to_close_timeout=timedelta(seconds=45),
                        retry_policy=_DEFAULT_RETRY,
                    )
                    for job in reconciled:
                        if job.is_terminal:
                            self._finished_job_ids.add(job.job_id)

            imported = await workflow.execute_activity(
                import_preparation_timeline,
                params,
                start_to_close_timeout=timedelta(minutes=15),
                heartbeat_timeout=timedelta(seconds=45),
                retry_policy=_DEFAULT_RETRY,
            )

            if imported.timeline_revision_id is None:
                await workflow.execute_activity(
                    fail_preparation_activity,
                    FailPreparationActivityInput(
                        recording_id=params.recording_id,
                        preparation_id=params.preparation_id,
                        failure_code=imported.failure_code or "media_processing_failed",
                    ),
                    start_to_close_timeout=timedelta(minutes=1),
                    retry_policy=_DEFAULT_RETRY,
                )
                return

            await workflow.execute_activity(
                build_preparation_subtitles,
                BuildSubtitlesActivityInput(
                    recording_id=params.recording_id,
                    preparation_id=params.preparation_id,
                    timeline_revision_id=imported.timeline_revision_id,
                ),
                start_to_close_timeout=timedelta(minutes=3),
                retry_policy=_DEFAULT_RETRY,
            )

            await workflow.execute_activity(
                build_preparation_chapters,
                BuildChaptersActivityInput(
                    recording_id=params.recording_id,
                    preparation_id=params.preparation_id,
                    timeline_revision_id=imported.timeline_revision_id,
                    duration_ms=imported.duration_ms,
                ),
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=_DEFAULT_RETRY,
            )

            await workflow.execute_activity(
                complete_preparation_activity,
                params,
                start_to_close_timeout=timedelta(minutes=1),
                retry_policy=_DEFAULT_RETRY,
            )
        except ActivityError as exc:
            workflow.logger.error(
                "Preparation workflow failed for recording=%s preparation=%s: %s",
                params.recording_id,
                params.preparation_id,
                exc,
            )
            await workflow.execute_activity(
                fail_preparation_activity,
                FailPreparationActivityInput(
                    recording_id=params.recording_id,
                    preparation_id=params.preparation_id,
                    failure_code="preparation_activity_failed",
                ),
                start_to_close_timeout=timedelta(minutes=1),
                retry_policy=_DEFAULT_RETRY,
            )
            raise
