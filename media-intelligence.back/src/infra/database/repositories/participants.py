from typing import ClassVar

from collections.abc import Sequence
from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from sqlalchemy import select

from src.domain.participants import (
    ConfidenceLevel,
    Participant,
    ParticipantEvidence,
    ParticipantOrigin,
    ParticipantPresence,
    SpeakerCluster,
    SpeakerClusterEvidence,
    SpeakerRevision,
    UserLink,
)
from src.infra.database.models import (
    ParticipantEvidenceOrm,
    ParticipantOrm,
    SpeakerClusterEvidenceOrm,
    SpeakerClusterOrm,
    SpeakerRevisionOrm,
)


class ParticipantDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: Participant) -> ParticipantOrm:
        return ParticipantOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            presence=entity.presence.value,
            display_name=entity.display_name,
            aliases=list(entity.aliases),
            role_hint=entity.role_hint,
            user_id=entity.user.id if entity.user is not None else None,
            user_origin=entity.user.origin.value if entity.user is not None else None,
            user_confidence=entity.user.confidence.value if entity.user is not None else None,
            confidence=entity.confidence.value,
            origin=entity.origin.value,
            talk_stats=dict(entity.talk_stats) if entity.talk_stats is not None else None,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: ParticipantOrm) -> Participant:
        user_link: UserLink | None = None

        if model.user_id is not None:
            user_link = UserLink(
                id=model.user_id,
                origin=ParticipantOrigin(model.user_origin) if model.user_origin else ParticipantOrigin.AUTOMATIC,
                confidence=ConfidenceLevel(model.user_confidence) if model.user_confidence else ConfidenceLevel.HIGH,
            )

        return Participant(
            id=model.id,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            presence=ParticipantPresence(model.presence),
            display_name=model.display_name,
            aliases=tuple(model.aliases),
            role_hint=model.role_hint,
            user=user_link,
            confidence=ConfidenceLevel(model.confidence),
            origin=ParticipantOrigin(model.origin),
            talk_stats=dict(model.talk_stats) if model.talk_stats is not None else None,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SpeakerClusterDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: SpeakerCluster) -> SpeakerClusterOrm:
        return SpeakerClusterOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            speaker_revision_id=entity.speaker_revision_id,
            timeline_revision_id=entity.timeline_revision_id,
            cluster_key=entity.cluster_key,
            display_label=entity.display_label,
            raw_speaker_keys=list(entity.raw_speaker_keys),
            participant_id=entity.participant_id,
            binding_confidence=entity.binding_confidence.value,
            accepted=entity.accepted,
            is_mixed=entity.is_mixed,
            talk_stats=dict(entity.talk_stats) if entity.talk_stats is not None else None,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: SpeakerClusterOrm) -> SpeakerCluster:
        return SpeakerCluster(
            id=model.id,
            recording_id=model.recording_id,
            speaker_revision_id=model.speaker_revision_id,
            timeline_revision_id=model.timeline_revision_id,
            cluster_key=model.cluster_key,
            display_label=model.display_label,
            raw_speaker_keys=tuple(model.raw_speaker_keys),
            participant_id=model.participant_id,
            binding_confidence=ConfidenceLevel(model.binding_confidence),
            accepted=model.accepted,
            is_mixed=model.is_mixed,
            talk_stats=dict(model.talk_stats) if model.talk_stats is not None else None,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class ParticipantEvidenceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: ParticipantEvidence) -> ParticipantEvidenceOrm:
        return ParticipantEvidenceOrm(
            id=entity.id,
            speaker_revision_id=entity.speaker_revision_id,
            participant_id=entity.participant_id,
            evidence_id=entity.evidence_id,
            reason=entity.reason,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: ParticipantEvidenceOrm) -> ParticipantEvidence:
        return ParticipantEvidence(
            id=model.id,
            speaker_revision_id=model.speaker_revision_id,
            participant_id=model.participant_id,
            evidence_id=model.evidence_id,
            reason=model.reason,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SpeakerClusterEvidenceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: SpeakerClusterEvidence) -> SpeakerClusterEvidenceOrm:
        return SpeakerClusterEvidenceOrm(
            id=entity.id,
            speaker_revision_id=entity.speaker_revision_id,
            speaker_cluster_id=entity.speaker_cluster_id,
            evidence_id=entity.evidence_id,
            reason=entity.reason,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: SpeakerClusterEvidenceOrm) -> SpeakerClusterEvidence:
        return SpeakerClusterEvidence(
            id=model.id,
            speaker_revision_id=model.speaker_revision_id,
            speaker_cluster_id=model.speaker_cluster_id,
            evidence_id=model.evidence_id,
            reason=model.reason,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


_participant_mapper = ParticipantDataMapper()
_cluster_mapper = SpeakerClusterDataMapper()
_participant_evidence_mapper = ParticipantEvidenceDataMapper()
_cluster_evidence_mapper = SpeakerClusterEvidenceDataMapper()


class SpeakerRevisionDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: SpeakerRevision) -> SpeakerRevisionOrm:
        return SpeakerRevisionOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            timeline_revision_id=entity.timeline_revision_id,
            number=entity.number,
            talk_summary=dict(entity.talk_summary) if entity.talk_summary is not None else None,
            resolution_meta=dict(entity.resolution_meta),
            participants=[_participant_mapper.to_model(p) for p in entity.participants],
            clusters=[_cluster_mapper.to_model(c) for c in entity.clusters],
            version=entity.version,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: SpeakerRevisionOrm) -> SpeakerRevision:
        return SpeakerRevision(
            id=model.id,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            timeline_revision_id=model.timeline_revision_id,
            number=model.number,
            talk_summary=dict(model.talk_summary) if model.talk_summary is not None else None,
            resolution_meta=dict(model.resolution_meta),
            participants=[_participant_mapper.from_model(p) for p in model.participants],
            clusters=[_cluster_mapper.from_model(c) for c in model.clusters],
            version=model.version,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SqlAlchemySpeakerRevisionRepository(SqlAlchemyRepository[SpeakerRevision, SpeakerRevisionOrm]):
    model = SpeakerRevisionOrm
    data_mapper = SpeakerRevisionDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "recordingId",
        "organizationId",
        "timelineRevisionId",
        "number",
        "createdAt",
    )

    async def update(self, entity: SpeakerRevision) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )

    async def add_evidences(
        self,
        *,
        participant_evidences: Sequence[ParticipantEvidence] = (),
        cluster_evidences: Sequence[SpeakerClusterEvidence] = (),
    ) -> None:
        if participant_evidences:
            self._session.add_all([_participant_evidence_mapper.to_model(item) for item in participant_evidences])
        if cluster_evidences:
            self._session.add_all([_cluster_evidence_mapper.to_model(item) for item in cluster_evidences])
        if participant_evidences or cluster_evidences:
            await self._session.flush()

    async def list_evidences(
        self,
        speaker_revision_id: UUID,
    ) -> tuple[tuple[ParticipantEvidence, ...], tuple[SpeakerClusterEvidence, ...]]:
        p_rows = await self._session.scalars(
            select(ParticipantEvidenceOrm).where(
                ParticipantEvidenceOrm.speaker_revision_id == speaker_revision_id,
            ),
        )
        c_rows = await self._session.scalars(
            select(SpeakerClusterEvidenceOrm).where(
                SpeakerClusterEvidenceOrm.speaker_revision_id == speaker_revision_id,
            ),
        )
        return (
            tuple(_participant_evidence_mapper.from_model(row) for row in p_rows.all()),
            tuple(_cluster_evidence_mapper.from_model(row) for row in c_rows.all()),
        )
