from datetime import timedelta
from uuid import UUID

from temporalio.client import Client
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError, RPCStatusCode

from src.application.preparation import MediaJobSettledDTO, PreparationTargetDTO
from src.domain.analysis import AnalysisCancellationRequested, AnalysisCreated
from src.domain.recordings import RecordingPreparationStarted
from src.domain.subtitles import SubtitleTranslationRequested

from .contracts import AnalysisWorkflowInput, SubtitleTranslationWorkflowInput
from .queues import ANALYSIS_TASK_QUEUE, PREPARATION_TASK_QUEUE, SUBTITLES_TASK_QUEUE
from .workflow_ids import analysis_workflow_id, preparation_workflow_id, subtitle_translation_workflow_id
from .workflows import RecordingPreparationWorkflow


async def handle_recording_preparation_started(
    event: RecordingPreparationStarted,
    *,
    client: Client,
) -> None:
    try:
        await client.start_workflow(
            RecordingPreparationWorkflow.run,
            PreparationTargetDTO(
                recording_id=event.recording_id,
                preparation_id=event.preparation_id,
            ),
            id=preparation_workflow_id(event.preparation_id),
            task_queue=PREPARATION_TASK_QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
            id_conflict_policy=WorkflowIDConflictPolicy.FAIL,
            execution_timeout=timedelta(hours=12),
        )
    except WorkflowAlreadyStartedError:
        return


async def handle_subtitle_translation_requested(
    event: SubtitleTranslationRequested,
    *,
    client: Client,
) -> None:
    try:
        await client.start_workflow(
            "mi.subtitles.translation",
            SubtitleTranslationWorkflowInput(
                recording_id=event.recording_id,
                track_id=event.track_id,
                source_track_id=event.source_track_id,
                language=event.language,
            ),
            id=subtitle_translation_workflow_id(event.track_id),
            task_queue=SUBTITLES_TASK_QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
            id_conflict_policy=WorkflowIDConflictPolicy.FAIL,
            execution_timeout=timedelta(hours=4),
        )
    except WorkflowAlreadyStartedError:
        return


async def handle_analysis_created(
    event: AnalysisCreated,
    *,
    client: Client,
) -> None:
    try:
        await client.start_workflow(
            "mi.analysis.run",
            AnalysisWorkflowInput(analysis_run_id=event.analysis_run_id),
            id=analysis_workflow_id(event.analysis_run_id),
            task_queue=ANALYSIS_TASK_QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
            id_conflict_policy=WorkflowIDConflictPolicy.FAIL,
            execution_timeout=timedelta(hours=12),
        )
    except WorkflowAlreadyStartedError:
        return


async def handle_analysis_cancellation_requested(
    event: AnalysisCancellationRequested,
    *,
    client: Client,
) -> None:
    handle = client.get_workflow_handle(analysis_workflow_id(event.analysis_run_id))
    try:
        await handle.signal("request_cancellation")
    except RPCError as exc:
        if exc.status in {RPCStatusCode.NOT_FOUND, RPCStatusCode.FAILED_PRECONDITION}:
            return
        raise


async def signal_media_job_settled(
    preparation_id: UUID,
    event: MediaJobSettledDTO,
    *,
    client: Client,
) -> None:
    handle = client.get_workflow_handle(preparation_workflow_id(preparation_id))
    try:
        await handle.signal(RecordingPreparationWorkflow.media_job_settled, event)
    except RPCError as exc:
        if exc.status in {RPCStatusCode.NOT_FOUND, RPCStatusCode.FAILED_PRECONDITION}:
            return
        raise
