from uuid import UUID

from temporalio import activity

from src.application.preparation import (
    BuildChaptersCommand,
    BuildSubtitlesCommand,
    FailPreparationCommand,
    ImportTimelineResultDTO,
    MediaJobStateDTO,
    PreparationTargetDTO,
    lifecycle,
    media_jobs,
    timeline_sync,
)
from src.infra.temporal.dependencies.preparation import get_preparation_deps, session_factory
from src.infra.temporal.names import ActivityNames


@activity.defn(name=ActivityNames.START_PREPARATION_MEDIA_JOBS)
async def start_preparation_media_jobs(target: PreparationTargetDTO) -> list[MediaJobStateDTO]:
    deps = get_preparation_deps()
    async with session_factory() as session:
        jobs = await media_jobs.start_media_jobs(
            target,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            uow=session,
        )
    return list(jobs)


@activity.defn(name=ActivityNames.RECONCILE_PREPARATION_MEDIA_JOBS)
async def reconcile_preparation_media_jobs(target: PreparationTargetDTO) -> list[MediaJobStateDTO]:
    deps = get_preparation_deps()
    async with session_factory() as session:
        jobs = await media_jobs.reconcile_media_jobs(
            target,
            preparation_repository=deps.preparation_repository(session),
            uow=session,
        )
    return list(jobs)


@activity.defn(name=ActivityNames.IMPORT_PREPARATION_TIMELINE)
async def import_preparation_timeline(target: PreparationTargetDTO) -> ImportTimelineResultDTO:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await timeline_sync.import_timeline(
            target,
            heartbeat=activity.heartbeat,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            uow=session,
        )


@activity.defn(name=ActivityNames.BUILD_PREPARATION_SUBTITLES)
async def build_preparation_subtitles(cmd: BuildSubtitlesCommand) -> UUID:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await lifecycle.build_subtitles(
            cmd,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            subtitle_repository=deps.subtitle_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name=ActivityNames.BUILD_PREPARATION_CHAPTERS)
async def build_preparation_chapters(cmd: BuildChaptersCommand) -> int:
    deps = get_preparation_deps()
    async with session_factory() as session:
        return await lifecycle.build_chapters(
            cmd,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name=ActivityNames.COMPLETE_PREPARATION)
async def complete_preparation(target: PreparationTargetDTO) -> None:
    deps = get_preparation_deps()
    async with session_factory() as session:
        await lifecycle.complete_preparation(
            target,
            recording_repository=deps.recording_repository(session),
            preparation_repository=deps.preparation_repository(session),
            timeline_repository=deps.timeline_repository(session),
            event_store=deps.event_store(session),
            outbox=deps.outbox(session),
            uow=session,
        )


@activity.defn(name=ActivityNames.FAIL_PREPARATION)
async def fail_preparation(cmd: FailPreparationCommand) -> None:
    deps = get_preparation_deps()
    async with session_factory() as session:
        await lifecycle.fail_preparation(
            cmd,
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
    complete_preparation,
    fail_preparation,
)

__all__ = [
    "PREPARATION_ACTIVITIES",
    "build_preparation_chapters",
    "build_preparation_subtitles",
    "complete_preparation",
    "fail_preparation",
    "import_preparation_timeline",
    "reconcile_preparation_media_jobs",
    "start_preparation_media_jobs",
]
