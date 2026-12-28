from src.application.preparation.dtos import RecordingPreparationResponse
from src.application.progress import ProgressSnapshot
from src.domain.recordings import RecordingPreparation


def build_recording_preparation_response(
    preparation: RecordingPreparation,
    *,
    progress: ProgressSnapshot,
) -> RecordingPreparationResponse:
    return RecordingPreparationResponse(
        id=preparation.id,
        recording_id=preparation.recording_id,
        organization_id=preparation.organization_id,
        effort=preparation.effort,
        status=preparation.status,
        stage=preparation.stage,
        timeline_revision_id=preparation.timeline_revision_id,
        original_subtitle_track_id=preparation.original_subtitle_track_id,
        speaker_revision_id=preparation.speaker_revision_id,
        limitations=dict(preparation.limitations),
        failure_code=preparation.failure_code,
        started_at=preparation.started_at,
        finished_at=preparation.finished_at,
        progress=progress,
        created_at=preparation.created_at,
        updated_at=preparation.updated_at,
    )
