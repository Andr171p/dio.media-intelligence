from uuid import UUID

from temporalio import activity

from src.application.preparation import DispatchedMediaJobDTO, ImportTimelineResultDTO, orchestration
from src.infra.temporal.contracts import (
    BuildChaptersActivityInput,
    BuildSubtitlesActivityInput,
    FailPreparationActivityInput,
    PreparationWorkflowInput,
)
from src.infra.temporal.dependencies.preparation import get_preparation_deps, session_factory


@activity.defn(name="mi.preparation.start_media_jobs")
async def start_preparation_media_jobs(
    params: PreparationWorkflowInput,
) -> list[DispatchedMediaJobDTO]:
    deps = get_preparation_deps()
    async with session_factory() as session:
        jobs = await orchestration.start_media_jobs(
            params.recording_id,
            params.preparation_id,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            uow=session,
        )
    return list(jobs)


@activity.defn(name="mi.preparation.reconcile_media_jobs")
async def reconcile_preparation_media_jobs(
    params: PreparationWorkflowInput,
) -> list[DispatchedMediaJobDTO]:
    deps = get_preparation_deps()
    async with session_factory() as session:
        jobs = await orchestration.reconcile_media_jobs(
            params.preparation_id,
            preparation_repository=deps.preparation_repository(session),
            uow=session,
        )
    return list(jobs)


@activity.defn(name="mi.preparation.import_timeline")
async def import_preparation_timeline(
    params: PreparationWorkflowInput,
) -> ImportTimelineResultDTO:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await orchestration.import_timeline(
            params.recording_id,
            params.preparation_id,
            heartbeat=activity.heartbeat,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            uow=session,
        )


@activity.defn(name="mi.preparation.build_subtitles")
async def build_preparation_subtitles(params: BuildSubtitlesActivityInput) -> UUID:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await orchestration.build_subtitles(
            params.recording_id,
            params.preparation_id,
            params.timeline_revision_id,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            subtitle_repository=deps.subtitle_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name="mi.preparation.build_chapters")
async def build_preparation_chapters(params: BuildChaptersActivityInput) -> int:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await orchestration.build_chapters(
            params.recording_id,
            params.preparation_id,
            params.timeline_revision_id,
            duration_ms=params.duration_ms,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name="mi.preparation.complete")
async def complete_preparation_activity(params: PreparationWorkflowInput) -> None:
    deps = get_preparation_deps()
    async with session_factory() as session:
        await orchestration.complete_preparation(
            params.recording_id,
            params.preparation_id,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name="mi.preparation.fail")
async def fail_preparation_activity(params: FailPreparationActivityInput) -> None:
    deps = get_preparation_deps()
    async with session_factory() as session:
        await orchestration.fail_preparation(
            params.recording_id,
            params.preparation_id,
            failure_code=params.failure_code,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


PREPARATION_ACTIVITIES = (
    start_preparation_media_jobs,
    reconcile_preparation_media_jobs,
    import_preparation_timeline,
    build_preparation_subtitles,
    build_preparation_chapters,
    complete_preparation_activity,
    fail_preparation_activity,
)

__all__ = [
    "PREPARATION_ACTIVITIES",
    "build_preparation_chapters",
    "build_preparation_subtitles",
    "complete_preparation_activity",
    "fail_preparation_activity",
    "import_preparation_timeline",
    "reconcile_preparation_media_jobs",
    "start_preparation_media_jobs",
]
