from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event, PublicEvent


@dataclass(frozen=True, kw_only=True)
class AnalysisCreated(Event):
    event_type: ClassVar[str] = "mi.analysis.created"

    analysis_run_id: UUID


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
class AnalysisResumed(Event):
    event_type: ClassVar[str] = "mi.analysis.resumed"

    analysis_run_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisCompleted(PublicEvent):
    event_type: ClassVar[str] = "mi.analysis.completed"

    analysis_run_id: UUID
    organization_id: UUID
    requested_by: UUID
    profile_version_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisPartial(PublicEvent):
    event_type: ClassVar[str] = "mi.analysis.partial"

    analysis_run_id: UUID
    organization_id: UUID
    requested_by: UUID
    profile_version_id: UUID


@dataclass(frozen=True, kw_only=True)
class AnalysisFailed(PublicEvent):
    event_type: ClassVar[str] = "mi.analysis.failed"

    analysis_run_id: UUID
    organization_id: UUID
    requested_by: UUID
    failure_code: str
