from enum import StrEnum

from src.domain.types import EffortTier


class AnalysisStatus(StrEnum):
    """Жизненный цикл ``AnalysisRun``.

    ``WAITING_INPUTS`` используется при пакетном запуске анализа одновременно с загрузкой записей,
    пока их ``TimelineRevision`` и ``SpeakerRevision`` ещё готовятся.
    """

    WAITING_INPUTS = "waiting_inputs"
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_terminal(self) -> bool:
        return self in {self.COMPLETED, self.PARTIAL, self.FAILED, self.CANCELLED}


__all__ = ["AnalysisStatus", "EffortTier"]
