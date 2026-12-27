"""SQLAlchemy-репозитории ревизии спикеров и связанных сущностей состава встречи."""

from typing import override

from collections.abc import Sequence
from uuid import UUID

from ddf.application.exceptions import ConcurrentModificationError
from ddf.infra.database.sqlalchemy import DataMapper, SqlAlchemyRepository
from sqlalchemy import select, update

from src.domain.speakers import (
    BindingConfidence,
    MentionKind,
    Participant,
    ParticipantMention,
    ParticipantOrigin,
    SpeakerBinding,
    SpeakerCluster,
    SpeakerRevision,
)
from src.infra.database.models import (
    ParticipantMentionOrm,
    ParticipantOrm,
    SpeakerBindingOrm,
    SpeakerClusterOrm,
    SpeakerRevisionOrm,
)


class SpeakerRevisionMapper(DataMapper[SpeakerRevision, SpeakerRevisionOrm]):
    def to_model(self, entity: SpeakerRevision) -> SpeakerRevisionOrm:
        return SpeakerRevisionOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            version=entity.version,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            timeline_revision_id=entity.timeline_revision_id,
            number=entity.number,
        )

    def from_model(self, model: SpeakerRevisionOrm) -> SpeakerRevision:
        return SpeakerRevision(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            version=model.version,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            timeline_revision_id=model.timeline_revision_id,
            number=model.number,
        )


class ParticipantMapper(DataMapper[Participant, ParticipantOrm]):
    def to_model(self, entity: Participant) -> ParticipantOrm:
        return ParticipantOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            display_name=entity.display_name,
            origin=entity.origin.value,
        )

    def from_model(self, model: ParticipantOrm) -> Participant:
        return Participant(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            display_name=model.display_name,
            origin=ParticipantOrigin(model.origin),
        )


class ParticipantMentionMapper(DataMapper[ParticipantMention, ParticipantMentionOrm]):
    def to_model(self, entity: ParticipantMention) -> ParticipantMentionOrm:
        return ParticipantMentionOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            kind=entity.kind.value,
            text=entity.text,
            participant_id=entity.participant_id,
            timeline_item_id=entity.timeline_item_id,
            payload=dict(entity.payload),
        )

    def from_model(self, model: ParticipantMentionOrm) -> ParticipantMention:
        return ParticipantMention(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            kind=MentionKind(model.kind),
            text=model.text,
            participant_id=model.participant_id,
            timeline_item_id=model.timeline_item_id,
            payload=model.payload,
        )


class SpeakerClusterMapper(DataMapper[SpeakerCluster, SpeakerClusterOrm]):
    def to_model(self, entity: SpeakerCluster) -> SpeakerClusterOrm:
        return SpeakerClusterOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            timeline_revision_id=entity.timeline_revision_id,
            speaker_key=entity.speaker_key,
        )

    def from_model(self, model: SpeakerClusterOrm) -> SpeakerCluster:
        return SpeakerCluster(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            timeline_revision_id=model.timeline_revision_id,
            speaker_key=model.speaker_key,
        )


class SpeakerBindingMapper(DataMapper[SpeakerBinding, SpeakerBindingOrm]):
    def to_model(self, entity: SpeakerBinding) -> SpeakerBindingOrm:
        return SpeakerBindingOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            participant_id=entity.participant_id,
            speaker_cluster_id=entity.speaker_cluster_id,
            timeline_item_id=entity.timeline_item_id,
            confidence=entity.confidence.value,
            accepted=entity.accepted,
            evidence=dict(entity.evidence),
        )

    def from_model(self, model: SpeakerBindingOrm) -> SpeakerBinding:
        return SpeakerBinding(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            participant_id=model.participant_id,
            speaker_cluster_id=model.speaker_cluster_id,
            timeline_item_id=model.timeline_item_id,
            confidence=BindingConfidence(model.confidence),
            accepted=model.accepted,
            evidence=model.evidence,
        )


class SqlAlchemySpeakerRevisionRepository(SqlAlchemyRepository[SpeakerRevision, SpeakerRevisionOrm]):
    model = SpeakerRevisionOrm
    data_mapper = SpeakerRevisionMapper()

    @override
    async def update(self, revision: SpeakerRevision) -> None:
        expected_version = revision.version - 1
        model = self.data_mapper.to_model(revision)

        stmt = (
            update(SpeakerRevisionOrm)
            .where(SpeakerRevisionOrm.id == revision.id, SpeakerRevisionOrm.version == expected_version)
            .values(
                updated_at=revision.updated_at,
                deleted_at=revision.deleted_at,
                version=revision.version,
                timeline_revision_id=model.timeline_revision_id,
                number=model.number,
            )
            .returning(SpeakerRevisionOrm.version)
        )
        result = await self._session.execute(stmt)

        if result.scalar_one_or_none() is None:
            raise ConcurrentModificationError(
                f"SpeakerRevision {revision.id!r} has been concurrently modified "
                f"(expected version: {expected_version}).",
            )


class SqlAlchemyParticipantRepository(SqlAlchemyRepository[Participant, ParticipantOrm]):
    model = ParticipantOrm
    data_mapper = ParticipantMapper()

    async def add_many(self, participants: Sequence[Participant]) -> None:
        for participant in participants:
            self._session.add(self.data_mapper.to_model(participant))
        await self._session.flush()

    async def list_by_revision(self, speaker_revision_id: UUID) -> list[Participant]:
        stmt = (
            select(ParticipantOrm)
            .where(
                ParticipantOrm.speaker_revision_id == speaker_revision_id,
                ParticipantOrm.deleted_at.is_(None),
            )
            .order_by(ParticipantOrm.created_at, ParticipantOrm.id)
        )
        result = await self._session.execute(stmt)
        return [self.data_mapper.from_model(model) for model in result.scalars().all()]


class SqlAlchemyParticipantMentionRepository(SqlAlchemyRepository[ParticipantMention, ParticipantMentionOrm]):
    model = ParticipantMentionOrm
    data_mapper = ParticipantMentionMapper()

    async def add_many(self, mentions: Sequence[ParticipantMention]) -> None:
        for mention in mentions:
            self._session.add(self.data_mapper.to_model(mention))
        await self._session.flush()

    async def list_by_revision(self, speaker_revision_id: UUID) -> list[ParticipantMention]:
        stmt = (
            select(ParticipantMentionOrm)
            .where(
                ParticipantMentionOrm.speaker_revision_id == speaker_revision_id,
                ParticipantMentionOrm.deleted_at.is_(None),
            )
            .order_by(ParticipantMentionOrm.created_at, ParticipantMentionOrm.id)
        )
        result = await self._session.execute(stmt)
        return [self.data_mapper.from_model(model) for model in result.scalars().all()]


class SqlAlchemySpeakerClusterRepository(SqlAlchemyRepository[SpeakerCluster, SpeakerClusterOrm]):
    model = SpeakerClusterOrm
    data_mapper = SpeakerClusterMapper()

    async def add_many(self, clusters: Sequence[SpeakerCluster]) -> None:
        for cluster in clusters:
            self._session.add(self.data_mapper.to_model(cluster))
        await self._session.flush()

    async def list_by_revision(self, speaker_revision_id: UUID) -> list[SpeakerCluster]:
        stmt = (
            select(SpeakerClusterOrm)
            .where(
                SpeakerClusterOrm.speaker_revision_id == speaker_revision_id,
                SpeakerClusterOrm.deleted_at.is_(None),
            )
            .order_by(SpeakerClusterOrm.created_at, SpeakerClusterOrm.id)
        )
        result = await self._session.execute(stmt)
        return [self.data_mapper.from_model(model) for model in result.scalars().all()]


class SqlAlchemySpeakerBindingRepository(SqlAlchemyRepository[SpeakerBinding, SpeakerBindingOrm]):
    model = SpeakerBindingOrm
    data_mapper = SpeakerBindingMapper()

    async def add_many(self, bindings: Sequence[SpeakerBinding]) -> None:
        for binding in bindings:
            self._session.add(self.data_mapper.to_model(binding))
        await self._session.flush()

    async def list_by_revision(self, speaker_revision_id: UUID) -> list[SpeakerBinding]:
        stmt = (
            select(SpeakerBindingOrm)
            .where(
                SpeakerBindingOrm.speaker_revision_id == speaker_revision_id,
                SpeakerBindingOrm.deleted_at.is_(None),
            )
            .order_by(SpeakerBindingOrm.created_at, SpeakerBindingOrm.id)
        )
        result = await self._session.execute(stmt)
        return [self.data_mapper.from_model(model) for model in result.scalars().all()]
