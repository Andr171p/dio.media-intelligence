from typing import ClassVar

from collections.abc import Sequence
from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from sqlalchemy import delete, select

from src.domain.subtitles import SubtitleCue, SubtitleTrack, SubtitleTrackKind, SubtitleTrackStatus
from src.infra.database.models import SubtitleCueOrm, SubtitleTrackOrm


class SubtitleTrackDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: SubtitleTrack) -> SubtitleTrackOrm:
        return SubtitleTrackOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            timeline_revision_id=entity.timeline_revision_id,
            kind=entity.kind.value,
            language=entity.language,
            source_track_id=entity.source_track_id,
            status=entity.status.value,
            cues_count=entity.cues_count,
            failure_code=entity.failure_code,
            version=entity.version,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: SubtitleTrackOrm) -> SubtitleTrack:
        return SubtitleTrack(
            id=model.id,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            timeline_revision_id=model.timeline_revision_id,
            kind=SubtitleTrackKind(model.kind),
            language=model.language,
            source_track_id=model.source_track_id,
            status=SubtitleTrackStatus(model.status),
            cues_count=model.cues_count,
            failure_code=model.failure_code,
            version=model.version,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SubtitleCueDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: SubtitleCue) -> SubtitleCueOrm:
        return SubtitleCueOrm(
            id=entity.id,
            track_id=entity.track_id,
            source_id=entity.source_id,
            cue_index=entity.cue_index,
            start_ms=entity.start_ms,
            end_ms=entity.end_ms,
            speaker_key=entity.speaker_key,
            text=entity.text,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: SubtitleCueOrm) -> SubtitleCue:
        return SubtitleCue(
            id=model.id,
            track_id=model.track_id,
            source_id=model.source_id,
            cue_index=model.cue_index,
            start_ms=model.start_ms,
            end_ms=model.end_ms,
            speaker_key=model.speaker_key,
            text=model.text,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


_cue_mapper = SubtitleCueDataMapper()


class SqlAlchemySubtitleTrackRepository(SqlAlchemyRepository[SubtitleTrack, SubtitleTrackOrm]):
    model = SubtitleTrackOrm
    data_mapper = SubtitleTrackDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "recordingId",
        "organizationId",
        "timelineRevisionId",
        "kind",
        "language",
        "status",
        "createdAt",
    )

    async def update(self, entity: SubtitleTrack) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )

    async def replace_cues(self, track_id: UUID, cues: Sequence[SubtitleCue]) -> None:
        await self._session.execute(delete(SubtitleCueOrm).where(SubtitleCueOrm.track_id == track_id))
        if cues:
            self._session.add_all([_cue_mapper.to_model(cue) for cue in cues])
        await self._session.flush()

    async def list_cues(self, track_id: UUID) -> tuple[SubtitleCue, ...]:
        stmt = (
            select(SubtitleCueOrm)
            .where(SubtitleCueOrm.track_id == track_id)
            .order_by(SubtitleCueOrm.cue_index.asc())
        )
        rows = await self._session.scalars(stmt)
        return tuple(_cue_mapper.from_model(row) for row in rows.all())

    async def list_by_timeline_revision(self, timeline_revision_id: UUID) -> tuple[SubtitleTrack, ...]:
        stmt = (
            select(SubtitleTrackOrm)
            .where(SubtitleTrackOrm.timeline_revision_id == timeline_revision_id)
            .order_by(SubtitleTrackOrm.created_at.asc())
        )
        rows = await self._session.scalars(stmt)
        return tuple(self.data_mapper.from_model(row) for row in rows.all())
