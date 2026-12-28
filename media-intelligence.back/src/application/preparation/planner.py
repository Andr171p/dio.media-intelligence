from typing import Literal, get_args

from dataclasses import dataclass

from src.domain import EffortTier

type QualityMode = Literal["fast", "balanced", "accuracy"]

_MODE_WEIGHTS: dict[QualityMode, int] = {mode: i for i, mode in enumerate(get_args(QualityMode))}


def _max_mode[ModeT: QualityMode](*modes: ModeT) -> ModeT:
    """Выбирает максимальный режим из представленных.

    O(N) так как ранний выход будет медленнее чем ``max`` на C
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
