from uuid import UUID

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from src.infra.temporal.contracts import MediaJobSignal, PreparationWorkflowInput


@workflow.defn(name="mi.recording.preparation")
class RecordingPreparationWorkflow:
    """Реактивный workflow подготовки записи.

    В срезе 1 принимает сигналы завершения задач из ``dio.media.srv``;
    полный pipeline планирования, потоковой сборки ``Timeline``, субтитров и глав подключается в срезе 2.
    """

    def __init__(self) -> None:
        self._finished_jobs: dict[UUID, MediaJobSignal] = {}

    @workflow.signal
    def media_job_finished(self, signal: MediaJobSignal) -> None:
        self._finished_jobs[signal.job_id] = signal

    @workflow.run
    async def run(self, params: PreparationWorkflowInput) -> None:
        workflow.logger.info(
            "RecordingPreparationWorkflow triggered for recording=%s preparation=%s",
            params.recording_id,
            params.preparation_id,
        )
