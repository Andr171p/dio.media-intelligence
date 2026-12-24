from typing import Final

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot

from .types import AnalysisStatus

_ALLOWED_TRANSITIONS: Final[dict[AnalysisStatus, set[AnalysisStatus]]] = {
    AnalysisStatus.PENDING: {
        AnalysisStatus.RUNNING,
        AnalysisStatus.CANCELLED,
        AnalysisStatus.FAILED,
    },
    AnalysisStatus.RUNNING: {
        AnalysisStatus.COMPLETED,
        AnalysisStatus.PARTIAL,
        AnalysisStatus.FAILED,
        AnalysisStatus.CANCELLED,
    },
}


@dataclass(frozen=True, slots=True)
class AnalysisInput:
    """Неизменяемый снимок входных данных конкретного анализа."""

    recording_id: UUID
    source_id: UUID
    timeline_revision_id: UUID
    speaker_revision_id: UUID
    duration_ms: int


@dataclass(kw_only=True, slots=True)
class AnalysisRun(AggregateRoot):
    """"""

    organization_id: UUID
    requested_by: UUID
    profile_version_id: UUID

    inputs: tuple[AnalysisInput]

    status: AnalysisStatus = AnalysisStatus.PENDING
    version: int = 1

    started_at: datetime | None = None
    cancellation_requested_at: datetime | None = None

    finished_at: datetime | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        if len({i.source_id for i in self.inputs}) != len(self.inputs):
            raise ValueError("Duplicate source")

    def transition(self, target: AnalysisStatus, *, now: datetime) -> None:
        if target not in _ALLOWED_TRANSITIONS.get(self.status, ()):
            raise ValueError(f"Invalid transition {self.status} -> {target}")

        self.status = target
        self.version += 1
        self.updated_at = now
