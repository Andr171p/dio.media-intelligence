from src.application.preparation.dtos import MediaJobProgressedDTO, RecordingPreparationResponse
from src.application.progress import ProgressSnapshot
from src.domain.recordings import RecordingPreparation

_OPERATION_TITLES: dict[str, str] = {
    "transcribe": "Распознавание речи",
    "video_analysis": "Анализ ключевых кадров видео",
    "ocr": "Распознавание текста на экране",
    "vision": "Анализ визуальных сцен",
    "frame_extraction": "Извлечение кадров видео",
}


def build_recording_preparation_response(
    preparation: RecordingPreparation,
    *,
    progress: ProgressSnapshot | None = None,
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


def format_media_job_progress_message(dto: MediaJobProgressedDTO) -> str:
    title = _OPERATION_TITLES.get(dto.operation, f"Обработка ({dto.operation})")
    if dto.completed is not None and dto.total is not None and dto.total > 0:
        return f"{title} ({dto.completed} из {dto.total})"
    return title


__all__ = ["build_recording_preparation_response", "format_media_job_progress_message"]
