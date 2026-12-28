from typing import Protocol

from collections.abc import Sequence
from uuid import UUID

from ddf.application.repositories import LockableRepository, Repository

from src.domain.analysis import AnalysisRun
from src.domain.findings import Finding, FindingEvidence


class AnalysisRunRepository(Repository[AnalysisRun], LockableRepository[AnalysisRun], Protocol):
    ...


class FindingRepository(Repository[Finding], Protocol):
    async def add_evidences(self, evidences: Sequence[FindingEvidence]) -> None: ...

    async def list_by_run(self, analysis_run_id: UUID) -> tuple[Finding, ...]: ...


__all__ = ["AnalysisRunRepository", "FindingRepository"]
