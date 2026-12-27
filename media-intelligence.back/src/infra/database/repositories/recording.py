from typing import override

from uuid import UUID

from ddf.application.exceptions import ConcurrentModificationError
from ddf.infra.database.sqlalchemy import DataMapper, SqlAlchemyRepository
from sqlalchemy import select, update

from src.domain.recordings import CaptureMode, Recording, RecordingSource, RecordingStatus, SourceOrigin
from src.infra.database.models import RecordingOrm, RecordingSourceOrm


class RecordingMapper(DataMapper[Recording, RecordingOrm]):
    def to_model(self, entity: Recording) -> RecordingOrm:
        return RecordingOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            version=entity.version,
            organization_id=entity.organization_id,
            created_by=entity.created_by,
            title=entity.title,
            description=entity.description,
            recorded_on=entity.recorded_on,
            language=entity.language,
            status=entity.status.value,
            current_timeline_revision_id=entity.current_timeline_revision_id,
            transcript_revision=entity.transcript_revision,
            current_speaker_revision_id=entity.current_speaker_revision_id,
            preparation=None if entity.preparation is None else dict(entity.preparation),
            limitations=None if entity.limitations is None else dict(entity.limitations),
        )

    def from_model(self, model: RecordingOrm) -> Recording:
        return Recording(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            version=model.version,
            organization_id=model.organization_id,
            created_by=model.created_by,
            title=model.title,
            description=model.description,
            recorded_on=model.recorded_on,
            language=model.language,
            status=RecordingStatus(model.status),
            current_timeline_revision_id=model.current_timeline_revision_id,
            transcript_revision=model.transcript_revision,
            current_speaker_revision_id=model.current_speaker_revision_id,
            preparation=model.preparation,
            limitations=model.limitations,
            sources=[],
        )


class RecordingSourceMapper(DataMapper[RecordingSource, RecordingSourceOrm]):
    def to_model(self, entity: RecordingSource) -> RecordingSourceOrm:
        return RecordingSourceOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            asset_id=entity.asset_id,
            origin=entity.origin.value,
            capture=entity.capture.value,
            position=entity.position,
            offset_ms=entity.offset_ms,
            duration_ms=entity.duration_ms,
            meta=dict(entity.meta),
        )

    def from_model(self, model: RecordingSourceOrm) -> RecordingSource:
        return RecordingSource(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            asset_id=model.asset_id,
            origin=SourceOrigin(model.origin),
            capture=CaptureMode(model.capture),
            position=model.position,
            offset_ms=model.offset_ms,
            duration_ms=model.duration_ms,
            meta=model.meta,
        )


class SqlAlchemyRecordingRepository(SqlAlchemyRepository[Recording, RecordingOrm]):
    model = RecordingOrm
    data_mapper = RecordingMapper()
    source_mapper = RecordingSourceMapper()

    async def _load_sources(self, recording_id: UUID) -> list[RecordingSource]:
        stmt = (
            select(RecordingSourceOrm)
            .where(
                RecordingSourceOrm.recording_id == recording_id,
                RecordingSourceOrm.deleted_at.is_(None),
            )
            .order_by(RecordingSourceOrm.position)
        )
        result = await self._session.execute(stmt)
        return [self.source_mapper.from_model(model) for model in result.scalars().all()]

    async def _hydrate(self, recording: Recording | None) -> Recording | None:
        if recording is None:
            return None

        recording.sources = await self._load_sources(recording.id)
        return recording

    async def _existing_source_ids(self, recording_id: UUID) -> set[UUID]:
        stmt = select(RecordingSourceOrm.id).where(RecordingSourceOrm.recording_id == recording_id)
        result = await self._session.execute(stmt)
        return set(result.scalars().all())

    async def _save_new_sources(self, recording: Recording) -> None:
        existing_ids = await self._existing_source_ids(recording.id)
        for source in recording.sources:
            if source.id not in existing_ids:
                self._session.add(self.source_mapper.to_model(source))

        await self._session.flush()

    async def _persist_sources(self, recording: Recording) -> None:
        existing_ids = await self._existing_source_ids(recording.id)
        for source in recording.sources:
            if source.id not in existing_ids:
                self._session.add(self.source_mapper.to_model(source))
                continue

            await self._session.execute(
                update(RecordingSourceOrm)
                .where(RecordingSourceOrm.id == source.id)
                .values(
                    updated_at=source.updated_at,
                    offset_ms=source.offset_ms,
                    duration_ms=source.duration_ms,
                ),
            )

        await self._session.flush()

    @override
    async def create(self, recording: Recording) -> Recording:
        created = await super().create(recording)
        await self._save_new_sources(recording)
        created.sources = list(recording.sources)
        return created

    @override
    async def read(self, uid: UUID) -> Recording | None:
        return await self._hydrate(await super().read(uid))

    @override
    async def read_for_update(self, uid: UUID, *, skip_locked: bool = False) -> Recording | None:
        return await self._hydrate(await super().read_for_update(uid, skip_locked=skip_locked))

    @override
    async def update(self, recording: Recording) -> None:
        expected_version = recording.version - 1
        model = self.data_mapper.to_model(recording)

        stmt = (
            update(RecordingOrm)
            .where(RecordingOrm.id == recording.id, RecordingOrm.version == expected_version)
            .values(
                updated_at=recording.updated_at,
                deleted_at=recording.deleted_at,
                version=recording.version,
                title=model.title,
                description=model.description,
                recorded_on=model.recorded_on,
                language=model.language,
                status=model.status,
                current_timeline_revision_id=model.current_timeline_revision_id,
                transcript_revision=model.transcript_revision,
                current_speaker_revision_id=model.current_speaker_revision_id,
                preparation=model.preparation,
                limitations=model.limitations,
            )
            .returning(RecordingOrm.version)
        )
        result = await self._session.execute(stmt)

        if result.scalar_one_or_none() is None:
            raise ConcurrentModificationError(
                f"Recording {recording.id!r} has been concurrently modified (expected version: {expected_version}).",
            )

        await self._persist_sources(recording)
