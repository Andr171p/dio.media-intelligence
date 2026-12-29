from typing import ClassVar

from collections.abc import Sequence
from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from sqlalchemy import select

from src.domain.analysis import AnalysisInput, AnalysisRun, AnalysisStatus, EffortTier
from src.domain.findings import EvidenceRelation, Finding, FindingEvidence, FindingStatus
from src.infra.database.models import AnalysisRunOrm, FindingEvidenceOrm, FindingOrm


class AnalysisRunDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: AnalysisRun) -> AnalysisRunOrm:
        return AnalysisRunOrm(
            id=entity.id,
            organization_id=entity.organization_id,
            requested_by=entity.requested_by,
            profile_version_id=entity.profile_version_id,
            requested_recording_ids=[str(rid) for rid in entity.requested_recording_ids],
            effort=entity.effort.value,
            inputs=[
                {
                    "recording_id": str(item.recording_id),
                    "timeline_revision_id": str(item.timeline_revision_id),
                    "speaker_revision_id": (
                        str(item.speaker_revision_id) if item.speaker_revision_id is not None else None
                    ),
                }
                for item in entity.inputs
            ],
            user_context=dict(entity.user_context),
            model_snapshot=dict(entity.model_snapshot),
            policy_snapshot=dict(entity.policy_snapshot),
            checkpoint=dict(entity.checkpoint),
            cache_key=entity.cache_key,
            limitation=dict(entity.limitation) if entity.limitation is not None else None,
            status=entity.status.value,
            version=entity.version,
            started_at=entity.started_at,
            cancellation_requested_at=entity.cancellation_requested_at,
            finished_at=entity.finished_at,
            failure_code=entity.failure_code,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: AnalysisRunOrm) -> AnalysisRun:
        return AnalysisRun(
            id=model.id,
            organization_id=model.organization_id,
            requested_by=model.requested_by,
            profile_version_id=model.profile_version_id,
            requested_recording_ids=tuple(UUID(rid) for rid in model.requested_recording_ids),
            effort=EffortTier(model.effort),
            inputs=tuple(
                AnalysisInput(
                    recording_id=UUID(str(item["recording_id"])),
                    timeline_revision_id=UUID(str(item["timeline_revision_id"])),
                    speaker_revision_id=(
                        UUID(str(item["speaker_revision_id"])) if item.get("speaker_revision_id") else None
                    ),
                )
                for item in model.inputs
            ),
            user_context=dict(model.user_context),
            model_snapshot=dict(model.model_snapshot),
            policy_snapshot=dict(model.policy_snapshot),
            checkpoint=dict(model.checkpoint),
            cache_key=model.cache_key,
            limitation=dict(model.limitation) if model.limitation is not None else None,
            status=AnalysisStatus(model.status),
            version=model.version,
            started_at=model.started_at,
            cancellation_requested_at=model.cancellation_requested_at,
            finished_at=model.finished_at,
            failure_code=model.failure_code,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class FindingDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: Finding) -> FindingOrm:
        return FindingOrm(
            id=entity.id,
            analysis_run_id=entity.analysis_run_id,
            organization_id=entity.organization_id,
            section_key=entity.section_key,
            position=entity.position,
            status=entity.status.value,
            data=dict(entity.data),
            is_provisional=entity.is_provisional,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: FindingOrm) -> Finding:
        return Finding(
            id=model.id,
            analysis_run_id=model.analysis_run_id,
            organization_id=model.organization_id,
            section_key=model.section_key,
            position=model.position,
            status=FindingStatus(model.status),
            data=dict(model.data),
            is_provisional=model.is_provisional,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class FindingEvidenceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: FindingEvidence) -> FindingEvidenceOrm:
        return FindingEvidenceOrm(
            id=entity.id,
            finding_id=entity.finding_id,
            evidence_id=entity.evidence_id,
            relation=entity.relation.value,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: FindingEvidenceOrm) -> FindingEvidence:
        return FindingEvidence(
            id=model.id,
            finding_id=model.finding_id,
            evidence_id=model.evidence_id,
            relation=EvidenceRelation(model.relation),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


_finding_evidence_mapper = FindingEvidenceDataMapper()


class SqlAlchemyAnalysisRunRepository(SqlAlchemyRepository[AnalysisRun, AnalysisRunOrm]):
    model = AnalysisRunOrm
    data_mapper = AnalysisRunDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "organizationId",
        "requestedBy",
        "profileVersionId",
        "status",
        "effort",
        "cacheKey",
        "createdAt",
    )

    async def update(self, entity: AnalysisRun) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )


class SqlAlchemyFindingRepository(SqlAlchemyRepository[Finding, FindingOrm]):
    model = FindingOrm
    data_mapper = FindingDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "analysisRunId",
        "organizationId",
        "sectionKey",
        "status",
        "isProvisional",
    )

    async def add_evidences(self, evidences: Sequence[FindingEvidence]) -> None:
        if not evidences:
            return
        self._session.add_all([_finding_evidence_mapper.to_model(item) for item in evidences])
        await self._session.flush()

    async def list_by_run(self, analysis_run_id: UUID) -> tuple[Finding, ...]:
        stmt = (
            select(FindingOrm)
            .where(FindingOrm.analysis_run_id == analysis_run_id)
            .order_by(FindingOrm.section_key.asc(), FindingOrm.position.asc())
        )
        rows = await self._session.scalars(stmt)
        return tuple(self.data_mapper.from_model(row) for row in rows.all())
