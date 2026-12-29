from typing import Literal, get_args

from dataclasses import dataclass

from src.application.media import ProcessingOperation
from src.domain import EffortTier
from src.domain.recordings import RecordingSource

type QualityMode = Literal["fast", "balanced", "accuracy"]

_MODE_WEIGHTS: dict[QualityMode, int] = {mode: i for i, mode in enumerate(get_args(QualityMode.__value__))}

_VIDEO_EXTENSIONS = (".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v")
_MIN_ISO_LANG_LEN = 2
_MAX_ISO_LANG_LEN = 3


def _max_mode[ModeT: QualityMode](*modes: ModeT) -> ModeT:
    """Выбирает максимальный режим из представленных.

    O(N) так как ранний выход будет медленнее чем ``max`` на C.
    """

    return max(modes, key=_MODE_WEIGHTS.__getitem__)


@dataclass(frozen=True, slots=True)
class MediaCapabilities:
    diarization: bool
    video_mode: Literal["fast", "balanced", "accuracy"]
    max_visual_frames: int
    ocr_mode: Literal["fast", "accuracy"]
    vision_mode: Literal["fast", "balanced", "accuracy"]

    def merge_floor(self, floor: MediaCapabilities | None) -> MediaCapabilities:
        """Поднимает отдельные возможности, если шаблон анализа требует более высокого уровня."""

        if floor is None:
            return self

        return MediaCapabilities(
            diarization=self.diarization or floor.diarization,
            video_mode=_max_mode(self.video_mode, floor.video_mode),
            max_visual_frames=max(self.max_visual_frames, floor.max_visual_frames),
            ocr_mode=_max_mode(self.ocr_mode, floor.ocr_mode),
            vision_mode=_max_mode(self.vision_mode, floor.vision_mode),
        )


# Декларативная таблица возможностей
_TIER_CAPABILITIES: dict[EffortTier, MediaCapabilities] = {
    EffortTier.FAST: MediaCapabilities(False, "fast", 60, "fast", "fast"),
    EffortTier.BALANCED: MediaCapabilities(True, "balanced", 360, "fast", "balanced"),
    EffortTier.DEEP: MediaCapabilities(True, "accuracy", 900, "accuracy", "accuracy"),
}


def capabilities_for_tier(
    effort: EffortTier,
    *,
    floor: MediaCapabilities | None = None,
) -> MediaCapabilities:
    return _TIER_CAPABILITIES[effort].merge_floor(floor)


def _is_video_source(source: RecordingSource) -> bool:
    content_type = str(source.meta.get("contentType") or source.meta.get("content_type") or "").lower()

    if content_type.startswith("video/"):
        return True

    if content_type.startswith("audio/"):
        return False

    filename = str(source.meta.get("filename") or "").lower()
    return filename.endswith(_VIDEO_EXTENSIONS)


def _normalize_iso_lang(language: str | None) -> str | None:
    if language is None:
        return None

    cleaned = language.strip().lower().split("-", maxsplit=1)[0].split("_", maxsplit=1)[0]

    if _MIN_ISO_LANG_LEN <= len(cleaned) <= _MAX_ISO_LANG_LEN and cleaned.isalpha():
        return cleaned

    return None


def plan_source_job(
    source: RecordingSource,
    *,
    effort: EffortTier,
    language: str | None = None,
    floor: MediaCapabilities | None = None,
) -> tuple[ProcessingOperation, dict[str, object]]:
    """Строит спецификацию единственной задачи ``dio.media.srv`` для источника записи."""

    caps = capabilities_for_tier(effort, floor=floor)
    norm_lang = _normalize_iso_lang(language)

    transcription_spec: dict[str, object] = {
        "profile": "fast" if effort is EffortTier.FAST else "accurate",
        "language": norm_lang,
        "diarization": caps.diarization,
        "word_timestamps": True,
    }

    if _is_video_source(source):
        ocr_langs = sorted({"en", "ru", *({norm_lang} if norm_lang else set())})
        return "video_analysis", {
            "mode": caps.video_mode,
            "content_type": "screen_share",
            "failure_policy": "best_effort",
            "max_visual_frames": caps.max_visual_frames,
            "transcription": transcription_spec,
            "ocr": {
                "mode": caps.ocr_mode,
                "languages": ocr_langs,
            },
            "vision": {
                "mode": caps.vision_mode,
                "language": norm_lang or "ru",
            },
        }

    return "transcribe", transcription_spec


__all__ = ["MediaCapabilities", "capabilities_for_tier", "plan_source_job"]
