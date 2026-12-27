"""Выбор операции Media и параметров обработки по типу содержимого источника."""

from collections.abc import Mapping

from src.application.media import ProcessingOperation
from src.domain.recordings import Recording, RecordingSource

from .dtos import PreparationSourcePlan
from .exceptions import UnsupportedPreparationSourceError

_AUDIO_PREFIX = "audio/"
_VIDEO_PREFIX = "video/"


class PreparationPlanner:
    """Собирает первую версию плана: речь для аудио, видеоанализ для видео."""

    def plan_source(self, recording: Recording, source: RecordingSource) -> PreparationSourcePlan:
        content_type = _content_type(source)
        language = recording.language

        if content_type.startswith(_AUDIO_PREFIX):
            return PreparationSourcePlan(
                source_id=source.id,
                asset_id=source.asset_id,
                operation="transcribe",
                params=_transcription_params(language),
            )

        if content_type.startswith(_VIDEO_PREFIX):
            return PreparationSourcePlan(
                source_id=source.id,
                asset_id=source.asset_id,
                operation="video_analysis",
                params=_video_analysis_params(language),
            )

        raise UnsupportedPreparationSourceError(source.id, content_type=content_type)

    def plan_recording(self, recording: Recording) -> list[PreparationSourcePlan]:
        return [self.plan_source(recording, source) for source in recording.sources]


def _content_type(source: RecordingSource) -> str:
    raw = source.meta.get("content_type")
    if not isinstance(raw, str) or not raw:
        raise UnsupportedPreparationSourceError(source.id, content_type=None)
    return raw


def _transcription_params(language: str | None) -> dict[str, object]:
    params: dict[str, object] = {
        "profile": "accurate",
        "word_timestamps": True,
        "diarization": True,
    }
    if language:
        params["language"] = language
    return params


def _video_analysis_params(language: str | None) -> dict[str, object]:
    return {
        "mode": "balanced",
        "content_type": "general",
        "failure_policy": "best_effort",
        "transcription": _transcription_params(language),
        "ocr": {"mode": "fast"},
        "vision": {"mode": "balanced"},
    }


def planned_operation(plan: PreparationSourcePlan) -> ProcessingOperation:
    operation = plan.operation
    if operation == "transcribe":
        return "transcribe"
    if operation == "video_analysis":
        return "video_analysis"
    if operation == "ocr":
        return "ocr"
    if operation == "vision":
        return "vision"
    raise UnsupportedPreparationSourceError(plan.source_id, content_type=operation)


def source_jobs_by_id(preparation: Mapping[str, object] | None) -> dict[str, dict[str, object]]:
    if not preparation:
        return {}

    jobs = preparation.get("jobs")
    if not isinstance(jobs, list):
        return {}

    indexed: dict[str, dict[str, object]] = {}
    for item in jobs:
        if isinstance(item, dict) and item.get("sourceId") is not None:
            indexed[str(item["sourceId"])] = item
    return indexed


__all__ = ["PreparationPlanner", "planned_operation", "source_jobs_by_id"]
