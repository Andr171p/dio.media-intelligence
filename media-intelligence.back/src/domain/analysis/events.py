"""Доменные события запуска, отмены и завершения анализа."""

from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


@dataclass(frozen=True, kw_only=True)
class AnalysisStarted(Event):
    event_type: ClassVar[str] = "mi.analysis.started"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisCancellationRequested(Event):
    event_type: ClassVar[str] = "mi.analysis.cancellation_requested"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisCancelled(Event):
    event_type: ClassVar[str] = "mi.analysis.cancelled"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisCompleted(Event):
    event_type: ClassVar[str] = "mi.analysis.completed"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisPartial(Event):
    event_type: ClassVar[str] = "mi.analysis.partial"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisFailed(Event):
    event_type: ClassVar[str] = "mi.analysis.failed"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisResumed(Event):
    event_type: ClassVar[str] = "mi.analysis.resumed"

    analysis_run_id: UUID
