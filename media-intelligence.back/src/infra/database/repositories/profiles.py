from typing import ClassVar

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned

from src.domain.profiles import AnalysisProfile, AnalysisProfileVersion, ProfileDraftStatus
from src.infra.database.models import AnalysisProfileOrm, AnalysisProfileVersionOrm


class AnalysisProfileDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: AnalysisProfile) -> AnalysisProfileOrm:
        return AnalysisProfileOrm(
            id=entity.id,
            organization_id=entity.organization_id,
            created_by=entity.created_by,
            key=entity.key,
            title=entity.title,
            draft_config=dict(entity.draft_config),
            draft_status=entity.draft_status.value,
            current_version_id=entity.current_version_id,
            current_version_number=entity.current_version_number,
            version=entity.version,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: AnalysisProfileOrm) -> AnalysisProfile:
        return AnalysisProfile(
            id=model.id,
            organization_id=model.organization_id,
            created_by=model.created_by,
            key=model.key,
            title=model.title,
            draft_config=dict(model.draft_config),
            draft_status=ProfileDraftStatus(model.draft_status),
            current_version_id=model.current_version_id,
            current_version_number=model.current_version_number,
            version=model.version,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class AnalysisProfileVersionDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: AnalysisProfileVersion) -> AnalysisProfileVersionOrm:
        return AnalysisProfileVersionOrm(
            id=entity.id,
            profile_id=entity.profile_id,
            organization_id=entity.organization_id,
            version_number=entity.version_number,
            format_version=entity.format_version,
            compiler_version=entity.compiler_version,
            config=dict(entity.config),
            compiled=dict(entity.compiled),
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: AnalysisProfileVersionOrm) -> AnalysisProfileVersion:
        return AnalysisProfileVersion(
            id=model.id,
            profile_id=model.profile_id,
            organization_id=model.organization_id,
            version_number=model.version_number,
            format_version=model.format_version,
            compiler_version=model.compiler_version,
            config=dict(model.config),
            compiled=dict(model.compiled),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SqlAlchemyAnalysisProfileRepository(SqlAlchemyRepository[AnalysisProfile, AnalysisProfileOrm]):
    model = AnalysisProfileOrm
    data_mapper = AnalysisProfileDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = ("organizationId", "createdBy", "key", "draftStatus", "createdAt")

    async def update(self, entity: AnalysisProfile) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )


class SqlAlchemyAnalysisProfileVersionRepository(
    SqlAlchemyRepository[AnalysisProfileVersion, AnalysisProfileVersionOrm],
):
    model = AnalysisProfileVersionOrm
    data_mapper = AnalysisProfileVersionDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = ("profileId", "organizationId", "versionNumber", "createdAt")
