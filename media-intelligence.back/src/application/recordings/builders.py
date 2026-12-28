"""Сборка и преобразование DTO."""

from src.application.progress import ProgressSnapshot
from src.application.recordings.dtos import RecordingDetailDTO, RecordingSourceResponse, RecordingSummaryDTO
from src.domain.recordings import Recording, RecordingSource


def build_recording_source_response(source: RecordingSource) -> RecordingSourceResponse:
    return RecordingSourceResponse(
        id=source.id,
        asset_id=source.asset_id,
        origin=source.origin,
        capture=source.capture,
        position=source.position,
        offset_ms=source.offset_ms,
        duration_ms=source.duration_ms,
        meta=dict(source.meta),
        created_at=source.created_at,
        updated_at=source.updated_at,
    )


def build_recording_summary_dto(recording: Recording) -> RecordingSummaryDTO:
    return RecordingSummaryDTO(
        id=recording.id,
        organization_id=recording.organization_id,
        created_by=recording.created_by,
        title=recording.title,
        language=recording.language,
        recorded_on=recording.recorded_on,
        effort=recording.effort,
        status=recording.status,
        active_preparation_id=recording.active_preparation_id,
        current_timeline_revision_id=recording.current_timeline_revision_id,
        current_speaker_revision_id=recording.current_speaker_revision_id,
        sources_count=len(recording.sources),
        created_at=recording.created_at,
        updated_at=recording.updated_at,
    )


def build_recording_detail_dto(
    recording: Recording,
    *,
    progress: ProgressSnapshot | None = None,
) -> RecordingDetailDTO:
    return RecordingDetailDTO(
        id=recording.id,
        organization_id=recording.organization_id,
        created_by=recording.created_by,
        title=recording.title,
        context=recording.context,
        language=recording.language,
        recorded_on=recording.recorded_on,
        effort=recording.effort,
        status=recording.status,
        active_preparation_id=recording.active_preparation_id,
        current_timeline_revision_id=recording.current_timeline_revision_id,
        current_speaker_revision_id=recording.current_speaker_revision_id,
        limitations=dict(recording.limitations) if recording.limitations is not None else None,
        sources=tuple(build_recording_source_response(source) for source in recording.sources),
        progress=progress,
        created_at=recording.created_at,
        updated_at=recording.updated_at,
    )
