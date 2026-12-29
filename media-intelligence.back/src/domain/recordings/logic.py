from datetime import datetime
from uuid import UUID

from .events import RecordingCreated
from .models import Recording
from .types import EffortTier


def create_recording(
    *,
    organization_id: UUID,
    created_by: UUID,
    title: str,
    context: str | None = None,
    recorded_on: datetime | None = None,
    language: str | None = None,
    effort: EffortTier = EffortTier.BALANCED,
    now: datetime,
) -> Recording:
    recording = Recording(
        organization_id=organization_id,
        created_by=created_by,
        title=title,
        context=context,
        recorded_on=recorded_on,
        language=language,
        effort=effort,
        created_at=now,
        updated_at=now,
    )
    recording.register_event(RecordingCreated(recording_id=recording.id, occurred_on=now))
    return recording


__all__ = ["create_recording"]
