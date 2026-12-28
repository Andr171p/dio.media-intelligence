from typing import Protocol

from ddf.application.repositories import LockableRepository, Repository

from src.domain.profiles import AnalysisProfile, AnalysisProfileVersion


class AnalysisProfileRepository(Repository[AnalysisProfile], LockableRepository[AnalysisProfile], Protocol):
    ...


class AnalysisProfileVersionRepository(Repository[AnalysisProfileVersion], Protocol):
    ...


__all__ = ["AnalysisProfileRepository", "AnalysisProfileVersionRepository"]
