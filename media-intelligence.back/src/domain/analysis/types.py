"""Статусы запуска анализа."""

from enum import StrEnum


class AnalysisStatus(StrEnum):
    """Жизненный цикл AnalysisRun."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def is_terminal(self) -> bool:
        return self in {self.COMPLETED, self.PARTIAL, self.FAILED, self.CANCELLED}
