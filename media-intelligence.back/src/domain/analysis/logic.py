from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from .events import AnalysisCreated
from .models import AnalysisRun
from .types import AnalysisStatus, EffortTier


def create_analysis_run(
    *,
    organization_id: UUID,
    requested_by: UUID,
    profile_version_id: UUID,
    requested_recording_ids: Sequence[UUID],
    effort: EffortTier = EffortTier.BALANCED,
    user_context: Mapping[str, object] | None = None,
    awaiting_inputs: bool = False,
    now: datetime,
) -> AnalysisRun:
    run = AnalysisRun(
        organization_id=organization_id,
        requested_by=requested_by,
        profile_version_id=profile_version_id,
        requested_recording_ids=tuple(requested_recording_ids),
        effort=effort,
        user_context=dict(user_context or {}),
        status=AnalysisStatus.WAITING_INPUTS if awaiting_inputs else AnalysisStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    run.register_event(AnalysisCreated(analysis_run_id=run.id, occurred_on=now))
    return run


__all__ = ["create_analysis_run"]
