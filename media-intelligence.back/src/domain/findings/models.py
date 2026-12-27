from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import UUID

from ddf.domain.models import AggregateRoot, Entity

from .types import EvidenceRelation, FindingStatus


@dataclass(kw_only=True)
class Finding(AggregateRoot):
    """Структурированный вывод раздела профиля анализа. Поля раздела хранятся в ``data``."""

    analysis_run_id: UUID
    organization_id: UUID

    section_key: str
    position: int = 0

    status: FindingStatus = FindingStatus.ACCEPTED
    data: Mapping[str, object] = field(default_factory=dict)

    is_provisional: bool = False


@dataclass(kw_only=True)
class FindingEvidence(Entity):
    finding_id: UUID
    evidence_id: UUID
    relation: EvidenceRelation
