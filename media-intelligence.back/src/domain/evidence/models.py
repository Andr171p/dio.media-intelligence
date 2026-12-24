from typing import Any

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from ddf.domain.models import AggregateRoot

from .types import EvidenceKind


@dataclass(kw_only=True)
class Evidence(AggregateRoot):
    """Конкретный источник, используемый для подтверждения.

    Поле ``reference`` определяет ссылку на артефакт доказательства: transcription, OCR, frame ...
    """

    recording_id: UUID
    source_id: UUID
    timeline_revision_id: UUID

    kind: EvidenceKind

    start_ms: int
    end_ms: int | None

    reference: Mapping[str, Any]
