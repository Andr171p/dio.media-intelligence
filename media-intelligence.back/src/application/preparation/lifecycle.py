from datetime import UTC, datetime
from uuid import UUID

from ddf.application.events import EventStore
from ddf.application.exceptions import NotFoundError
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork
from ddf.application.utils import get_or_raise_not_found
from ddf.domain.utils import apply_changes

from src.application.common.events import persist_domain_events
from src.application.progress import (
    progress_tracker,
    stage_recording_progress,
    terminal_recording_progress,
)
from src.application.recordings import RecordingPreparationRepository, RecordingRepository
from src.application.subtitles import SubtitleTrackRepository
from src.application.subtitles.segmenter import segment_speech_items_to_cues
from src.application.timeline import TimelineRevisionRepository
from src.application.timeline.chapters import build_chapters_for_timeline
from src.domain.recordings import (
    PreparationStage,
    PreparationStatus,
    Recording,
    RecordingPreparation,
)
from src.domain.subtitles import SubtitleTrack, SubtitleTrackKind, SubtitleTrackStatus
from src.domain.timeline import (
    TimelineChaptersPublished,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionStatus,
)

from .dtos import (
    BuildChaptersCommand,
    BuildSubtitlesCommand,
    FailPreparationCommand,
    PreparationTargetDTO,
)


async def build_subtitles(
    cmd: BuildSubtitlesCommand,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    subtitle_repository: SubtitleTrackRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> UUID:
    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        cmd.preparation_id,
        RecordingPreparation,
    )
    recording = await get_or_raise_not_found(recording_repository.read, cmd.recording_id, Recording)

    now = datetime.now(UTC)
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_SUBTITLES,
            percent=79,
            message="Формирование оригинальной дорожки субтитров",
            now=now,
        ),
    )

    existing_tracks = await subtitle_repository.list_by_timeline_revision(cmd.timeline_revision_id)
    if (
        existing_original := next((t for t in existing_tracks if t.kind is SubtitleTrackKind.ORIGINAL), None)
    ) is not None:
        apply_changes(
            preparation,
            stage=PreparationStage.BUILDING_SUBTITLES,
            original_subtitle_track_id=existing_original.id,
        )
        await preparation_repository.update(preparation)
        await uow.commit()
        return existing_original.id

    speech_items = await timeline_repository.list_items(cmd.timeline_revision_id, kind=TimelineItemKind.SPEECH)
    track = SubtitleTrack(
        recording_id=recording.id,
        organization_id=recording.organization_id,
        timeline_revision_id=cmd.timeline_revision_id,
        kind=SubtitleTrackKind.ORIGINAL,
        language=recording.language or "und",
        status=SubtitleTrackStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    cues = segment_speech_items_to_cues(track.id, speech_items, now=now)
    track.mark_ready(cues_count=len(cues), now=now)

    await subtitle_repository.create(track)
    await subtitle_repository.replace_cues(track.id, cues)

    apply_changes(
        preparation,
        stage=PreparationStage.BUILDING_SUBTITLES,
        original_subtitle_track_id=track.id,
    )
    await preparation_repository.update(preparation)
    await persist_domain_events(track, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_SUBTITLES,
            percent=82,
            message=f"Субтитры готовы ({len(cues)} титров)",
            now=datetime.now(UTC),
        ),
    )
    return track.id


async def build_chapters(
    cmd: BuildChaptersCommand,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> int:
    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        cmd.preparation_id,
        RecordingPreparation,
    )
    recording = await get_or_raise_not_found(recording_repository.read, cmd.recording_id, Recording)
    revision = await get_or_raise_not_found(
        timeline_repository.read_for_update,
        cmd.timeline_revision_id,
        TimelineRevision,
    )

    now = datetime.now(UTC)
    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_CHAPTERS,
            percent=85,
            message="Разбиение записи на смысловые главы",
            now=now,
        ),
    )

    # Для сборки дайджеста глав массивы пословных тайм-кодов payload не нужны - откладываем их чтение в БД
    items = await timeline_repository.list_items(cmd.timeline_revision_id, include_payload=False)
    chapters, chapter_limitation = await build_chapters_for_timeline(
        recording,
        timeline_revision_id=cmd.timeline_revision_id,
        items=items,
        duration_ms=cmd.duration_ms,
        now=now,
    )
    await timeline_repository.replace_chapters(cmd.timeline_revision_id, chapters)

    revision.register_event(
        TimelineChaptersPublished(
            recording_id=recording.id,
            timeline_revision_id=cmd.timeline_revision_id,
            chapters_count=len(chapters),
            occurred_on=now,
        ),
    )

    merged_limitations = dict(preparation.limitations)
    if chapter_limitation is not None:
        merged_limitations["chapters"] = chapter_limitation

    apply_changes(
        preparation,
        stage=PreparationStage.BUILDING_CHAPTERS,
        limitations=merged_limitations,
    )
    await timeline_repository.update(revision)
    await preparation_repository.update(preparation)
    await persist_domain_events(revision, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        stage_recording_progress(
            recording.id,
            stage=PreparationStage.BUILDING_CHAPTERS,
            percent=95,
            message=f"Оглавление сформировано ({len(chapters)} глав)",
            now=datetime.now(UTC),
        ),
    )
    return len(chapters)


async def complete_preparation(
    target: PreparationTargetDTO,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> None:
    preparation = await get_or_raise_not_found(
        preparation_repository.read_for_update,
        target.preparation_id,
        RecordingPreparation,
    )
    if preparation.status is PreparationStatus.SUCCEEDED:
        return

    recording = await get_or_raise_not_found(
        recording_repository.read_for_update,
        target.recording_id,
        Recording,
    )
    if (timeline_revision_id := preparation.timeline_revision_id) is None:
        raise NotFoundError(f"Preparation {target.preparation_id} has no timeline_revision_id.")

    revision = await get_or_raise_not_found(
        timeline_repository.read_for_update,
        timeline_revision_id,
        TimelineRevision,
    )

    now = datetime.now(UTC)
    if revision.status is TimelineRevisionStatus.BUILDING:
        revision.publish(now=now)

    preparation.complete(now=now)
    recording.complete_preparation(
        preparation_id=preparation.id,
        timeline_revision_id=revision.id,
        speaker_revision_id=preparation.speaker_revision_id,
        limitations=preparation.limitations or None,
        now=now,
    )

    await timeline_repository.update(revision)
    await preparation_repository.update(preparation)
    await recording_repository.update(recording)
    await persist_domain_events(revision, recording, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        terminal_recording_progress(
            recording.id,
            status=recording.status,
            message="Подготовка записи завершена",
            now=now,
        ),
    )


async def fail_preparation(
    cmd: FailPreparationCommand,
    *,
    recording_repository: RecordingRepository,
    preparation_repository: RecordingPreparationRepository,
    timeline_repository: TimelineRevisionRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> None:
    if (preparation := await preparation_repository.read_for_update(cmd.preparation_id)) is None:
        return

    if preparation.status.is_terminal:
        return

    if (recording := await recording_repository.read_for_update(cmd.recording_id)) is None:
        return

    now = datetime.now(UTC)
    aggregates_with_events: list[TimelineRevision | Recording] = []

    if preparation.timeline_revision_id is not None:
        revision = await timeline_repository.read_for_update(preparation.timeline_revision_id)
        if revision is not None and revision.status is TimelineRevisionStatus.BUILDING:
            revision.fail(now=now)
            await timeline_repository.update(revision)
            aggregates_with_events.append(revision)

    preparation.fail(failure_code=cmd.failure_code, now=now)
    if recording.active_preparation_id == preparation.id:
        recording.fail_preparation(
            preparation_id=preparation.id,
            failure_code=cmd.failure_code,
            now=now,
        )
        await recording_repository.update(recording)
        aggregates_with_events.append(recording)

    await preparation_repository.update(preparation)
    if aggregates_with_events:
        await persist_domain_events(*aggregates_with_events, event_store=event_store, outbox=outbox)
    await uow.commit()

    await progress_tracker.publish(
        terminal_recording_progress(
            recording.id,
            status=recording.status,
            message=f"Не удалось подготовить запись ({cmd.failure_code})",
            now=now,
        ),
    )


__all__ = ["build_chapters", "build_subtitles", "complete_preparation", "fail_preparation"]
