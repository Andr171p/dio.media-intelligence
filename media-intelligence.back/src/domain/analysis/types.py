from enum import StrEnum


class AnalysisStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"  # часть материала недоступна либо анализ ограничен бюджетом.
    FAILED = "failed"
    CANCELLED = "cancelled"
