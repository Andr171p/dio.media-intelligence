"""Фабрики записи: создание агрегата и регистрация доменного события."""

from datetime import datetime
from uuid import UUID

from .events import RecordingCreated
from .models import Recording


def create_recording(
    *,
    organization_id: UUID,
    created_by: UUID,
    title: str,
    description: str | None = None,
    recorded_on: datetime | None = None,
    language: str | None = None,
    now: datetime,
) -> Recording:
    """Создаёт черновик записи и регистрирует ``RecordingCreated``."""

    recording = Recording(
        organization_id=organization_id,
        created_by=created_by,
        title=title,
        description=description,
        recorded_on=recorded_on,
        language=language,
        created_at=now,
        updated_at=now,
    )
    recording.register_event(RecordingCreated(recording_id=recording.id, occurred_on=now))
    return recording


__all__ = ["create_recording"]
