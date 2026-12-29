from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import UUID

from ddf.domain.models import AggregateRoot

from .exceptions import EvidenceInvariantError
from .types import EvidenceKind


@dataclass(kw_only=True)
class Evidence(AggregateRoot):
    """Единый проверяемый источник факта внутри ревизии ``Timeline``.

    Переиспользуется как для подтверждения идентификации участников/спикеров,
    так и для подтверждения бизнес-выводов ``Finding``.
    """

    organization_id: UUID
    recording_id: UUID
    source_id: UUID
    timeline_revision_id: UUID

    kind: EvidenceKind
    content_hash: str

    start_ms: int
    end_ms: int | None = None

    reference: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.start_ms < 0:
            raise EvidenceInvariantError("Evidence start cannot be negative.")

        if self.end_ms is not None and self.end_ms < self.start_ms:
            raise EvidenceInvariantError("Evidence end cannot be earlier than start.")
