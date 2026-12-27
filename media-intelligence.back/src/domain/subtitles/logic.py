from datetime import datetime
from uuid import UUID

from .events import SubtitleTrackReady, SubtitleTranslationRequested
from .models import SubtitleTrack
from .types import SubtitleTrackKind, SubtitleTrackStatus


def publish_original_track(
    *,
    recording_id: UUID,
    organization_id: UUID,
    timeline_revision_id: UUID,
    language: str,
    cues_count: int,
    now: datetime,
) -> SubtitleTrack:
    track = SubtitleTrack(
        recording_id=recording_id,
        organization_id=organization_id,
        timeline_revision_id=timeline_revision_id,
        kind=SubtitleTrackKind.ORIGINAL,
        language=language,
        status=SubtitleTrackStatus.READY,
        cues_count=cues_count,
        created_at=now,
        updated_at=now,
    )
    track.register_event(
        SubtitleTrackReady(
            recording_id=recording_id,
            organization_id=organization_id,
            track_id=track.id,
            timeline_revision_id=timeline_revision_id,
            kind=track.kind.value,
            language=language,
            occurred_on=now,
        ),
    )
    return track


def request_translated_track(
    *,
    recording_id: UUID,
    organization_id: UUID,
    timeline_revision_id: UUID,
    source_track_id: UUID,
    language: str,
    now: datetime,
) -> SubtitleTrack:
    track = SubtitleTrack(
        recording_id=recording_id,
        organization_id=organization_id,
        timeline_revision_id=timeline_revision_id,
        kind=SubtitleTrackKind.TRANSLATED,
        language=language,
        source_track_id=source_track_id,
        status=SubtitleTrackStatus.PENDING,
        created_at=now,
        updated_at=now,
    )
    track.register_event(
        SubtitleTranslationRequested(
            recording_id=recording_id,
            track_id=track.id,
            source_track_id=source_track_id,
            language=language,
            occurred_on=now,
        ),
    )
    return track


__all__ = ["publish_original_track", "request_translated_track"]
