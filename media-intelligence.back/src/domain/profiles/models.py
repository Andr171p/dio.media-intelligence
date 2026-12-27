"""Профиль анализа и его неизменяемая опубликованная версия."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from ddf.domain.models import AggregateRoot

from .events import AnalysisProfilePublished
from .exceptions import InvalidProfileStateError
from .types import ProfileDraftStatus


@dataclass(kw_only=True)
class AnalysisProfile(AggregateRoot):
    """Настраиваемый сценарий анализа. Черновик можно менять до публикации."""

    organization_id: UUID
    created_by: UUID

    key: str
    title: str

    draft_config: Mapping[str, object]
    draft_status: ProfileDraftStatus = ProfileDraftStatus.DRAFT

    current_version_id: UUID | None = None
    current_version_number: int = 0

    version: int = 0

    def replace_draft(self, *, config: Mapping[str, object], title: str | None = None, now: datetime) -> None:
        self.draft_config = dict(config)
        if title is not None:
            self.title = title

        self.draft_status = ProfileDraftStatus.DRAFT
        self._touch(now)

    def mark_validated(self, *, now: datetime) -> None:
        self.draft_status = ProfileDraftStatus.VALIDATED
        self._touch(now)

    def mark_previewed(self, *, now: datetime) -> None:
        if self.draft_status is ProfileDraftStatus.DRAFT:
            raise InvalidProfileStateError("Cannot preview a profile that has not been validated.")

        self.draft_status = ProfileDraftStatus.PREVIEWED
        self._touch(now)

    def publish(
        self,
        *,
        compiled: Mapping[str, object],
        format_version: str,
        compiler_version: str,
        now: datetime,
    ) -> AnalysisProfileVersion:
        if self.draft_status is ProfileDraftStatus.DRAFT:
            raise InvalidProfileStateError("Cannot publish a profile that has not been validated.")

        version_number = self.current_version_number + 1
        published = AnalysisProfileVersion(
            profile_id=self.id,
            organization_id=self.organization_id,
            version_number=version_number,
            format_version=format_version,
            compiler_version=compiler_version,
            config=dict(self.draft_config),
            compiled=dict(compiled),
            created_at=now,
            updated_at=now,
        )
        self.current_version_id = published.id
        self.current_version_number = version_number
        self._touch(now)
        self.register_event(
            AnalysisProfilePublished(
                profile_id=self.id,
                profile_version_id=published.id,
                version_number=version_number,
                occurred_on=now,
            ),
        )
        return published

    def _touch(self, now: datetime) -> None:
        self.updated_at = now
        self.version += 1


@dataclass(kw_only=True)
class AnalysisProfileVersion(AggregateRoot):
    """Опубликованная версия профиля. После публикации не изменяется."""

    profile_id: UUID
    organization_id: UUID

    version_number: int
    format_version: str
    compiler_version: str

    config: Mapping[str, object]
    compiled: Mapping[str, object]
