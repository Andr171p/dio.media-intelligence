from typing import ClassVar

from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from sqlalchemy import ColumnElement, delete, select

from src.domain.recordings import (
    CaptureMode,
    EffortTier,
    PreparationStage,
    PreparationStatus,
    Recording,
    RecordingPreparation,
    RecordingSource,
    RecordingStatus,
    SourceOrigin,
)
from src.infra.database.models import RecordingOrm, RecordingPreparationOrm, RecordingSourceOrm


class RecordingSourceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: RecordingSource) -> RecordingSourceOrm:
        return RecordingSourceOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            asset_id=entity.asset_id,
            origin=entity.origin.value,
            capture=entity.capture.value,
            position=entity.position,
            offset_ms=entity.offset_ms,
            duration_ms=entity.duration_ms,
            meta=dict(entity.meta),
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: RecordingSourceOrm) -> RecordingSource:
        return RecordingSource(
            id=model.id,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            asset_id=model.asset_id,
            origin=SourceOrigin(model.origin),
            capture=CaptureMode(model.capture),
            position=model.position,
            offset_ms=model.offset_ms,
            duration_ms=model.duration_ms,
            meta=dict(model.meta),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


_source_mapper = RecordingSourceDataMapper()


class RecordingDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: Recording) -> RecordingOrm:
        return RecordingOrm(
            id=entity.id,
            organization_id=entity.organization_id,
            created_by=entity.created_by,
            title=entity.title,
            context=entity.context,
            language=entity.language,
            recorded_on=entity.recorded_on,
            effort=entity.effort.value,
            status=entity.status.value,
            version=entity.version,
            active_preparation_id=entity.active_preparation_id,
            current_timeline_revision_id=entity.current_timeline_revision_id,
            current_speaker_revision_id=entity.current_speaker_revision_id,
            limitations=dict(entity.limitations) if entity.limitations is not None else None,
            sources=[_source_mapper.to_model(source) for source in entity.sources],
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: RecordingOrm) -> Recording:
        ordered_sources = sorted(model.sources, key=lambda s: s.position)
        return Recording(
            id=model.id,
            organization_id=model.organization_id,
            created_by=model.created_by,
            title=model.title,
            context=model.context,
            language=model.language,
            recorded_on=model.recorded_on,
            effort=EffortTier(model.effort),
            status=RecordingStatus(model.status),
            version=model.version,
            active_preparation_id=model.active_preparation_id,
            current_timeline_revision_id=model.current_timeline_revision_id,
            current_speaker_revision_id=model.current_speaker_revision_id,
            limitations=dict(model.limitations) if model.limitations is not None else None,
            sources=[_source_mapper.from_model(source) for source in ordered_sources],
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class RecordingPreparationDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: RecordingPreparation) -> RecordingPreparationOrm:
        return RecordingPreparationOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            effort=entity.effort.value,
            status=entity.status.value,
            stage=entity.stage.value,
            version=entity.version,
            timeline_revision_id=entity.timeline_revision_id,
            original_subtitle_track_id=entity.original_subtitle_track_id,
            speaker_revision_id=entity.speaker_revision_id,
            media_jobs=[dict(job) for job in entity.media_jobs],
            limitations=dict(entity.limitations),
            started_at=entity.started_at,
            finished_at=entity.finished_at,
            failure_code=entity.failure_code,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: RecordingPreparationOrm) -> RecordingPreparation:
        return RecordingPreparation(
            id=model.id,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            effort=EffortTier(model.effort),
            status=PreparationStatus(model.status),
            stage=PreparationStage(model.stage),
            version=model.version,
            timeline_revision_id=model.timeline_revision_id,
            original_subtitle_track_id=model.original_subtitle_track_id,
            speaker_revision_id=model.speaker_revision_id,
            media_jobs=tuple(dict(job) for job in model.media_jobs),
            limitations=dict(model.limitations),
            started_at=model.started_at,
            finished_at=model.finished_at,
            failure_code=model.failure_code,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


def _search_recording_title(query: str) -> ColumnElement[bool]:
    return RecordingOrm.title.ilike(f"%{query}%")


class SqlAlchemyRecordingRepository(SqlAlchemyRepository[Recording, RecordingOrm]):
    model = RecordingOrm
    data_mapper = RecordingDataMapper()
    search = staticmethod(_search_recording_title)
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "organizationId",
        "createdBy",
        "status",
        "effort",
        "language",
        "recordedOn",
        "createdAt",
        "updatedAt",
    )

    async def update(self, entity: Recording) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )
        source_ids = [source.id for source in entity.sources]
        if source_ids:
            await self._session.execute(
                delete(RecordingSourceOrm).where(
                    RecordingSourceOrm.recording_id == entity.id,
                    RecordingSourceOrm.id.not_in(source_ids),
                ),
            )
        else:
            await self._session.execute(
                delete(RecordingSourceOrm).where(RecordingSourceOrm.recording_id == entity.id),
            )

        for source in entity.sources:
            await self._session.merge(_source_mapper.to_model(source))

        await self._session.flush()


class SqlAlchemyRecordingPreparationRepository(
    SqlAlchemyRepository[RecordingPreparation, RecordingPreparationOrm],
):
    model = RecordingPreparationOrm
    data_mapper = RecordingPreparationDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "recordingId",
        "organizationId",
        "timelineRevisionId",
        "status",
        "stage",
        "effort",
        "createdAt",
        "updatedAt",
    )

    async def update(self, entity: RecordingPreparation) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )

    async def find_by_media_job_id(
        self,
        job_id: UUID,
        *,
        for_update: bool = False,
    ) -> RecordingPreparation | None:
        stmt = (
            select(RecordingPreparationOrm)
            .where(RecordingPreparationOrm.media_jobs.contains([{"job_id": str(job_id)}]))
            .order_by(RecordingPreparationOrm.created_at.desc())
            .limit(1)
        )
        if for_update:
            stmt = stmt.with_for_update()

        model = await self._session.scalar(stmt)
        return None if model is None else self.data_mapper.from_model(model)
