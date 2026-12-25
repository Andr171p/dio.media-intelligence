"""Доменные события публикации профиля анализа."""

from typing import ClassVar

from dataclasses import dataclass
from uuid import UUID

from ddf.domain.events import Event


@dataclass(frozen=True, kw_only=True)
class AnalysisProfilePublished(Event):
    event_type: ClassVar[str] = "mi.profile.published"

    profile_id: UUID
    profile_version_id: UUID
    version_number: int
