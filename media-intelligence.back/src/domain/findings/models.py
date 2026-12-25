"""Вывод раздела профиля и связь вывода с доказательством."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .types import EvidenceRelation, FindingStatus


@dataclass(kw_only=True)
class Finding(AggregateRoot):
    """Вывод анализа в стабильной оболочке раздела. Динамические поля лежат в data."""

    analysis_run_id: UUID
    organization_id: UUID
    section_key: str
    data: Mapping[str, object] = field(default_factory=dict)
    status: FindingStatus = FindingStatus.ACCEPTED
    is_provisional: bool = False


@dataclass(kw_only=True)
class FindingEvidence(Entity):
    """Связь вывода с доказательством: подтверждает, противоречит или даёт контекст."""

    finding_id: UUID
    evidence_id: UUID
    relation: EvidenceRelation
