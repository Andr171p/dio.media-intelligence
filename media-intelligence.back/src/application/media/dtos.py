from typing import Literal

from enum import StrEnum
from uuid import UUID

from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt
from pydantic.alias_generators import to_camel

type ProcessingOperation = Literal["transcribe", "ocr", "vision", "video_analysis", "frame_extraction"]


class AssetStatus(StrEnum):
    PENDING = "pending"
    QUARANTINED = "quarantined"
    READY = "ready"
    REJECTED = "rejected"
    FAILED = "failed"
    DELETING = "deleting"
    DELETED = "deleted"


class FileMeta(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

    filename: str
    size_bytes: NonNegativeInt
    content_type: str


class MediaAsset(BaseModel):
    """Снимок медиа-объекта Media, достаточный, чтобы прикрепить источник записи."""

    model_config = ConfigDict(
        frozen=True,
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    id: UUID
    status: AssetStatus
    meta: FileMeta | None = None
    created_at: AwareDatetime
    ready_at: AwareDatetime | None = None
    deleted_at: AwareDatetime | None = None


class MediaDownloadGrant(BaseModel):
    """Короткоживущее разрешение на скачивание объекта из Media."""

    model_config = ConfigDict(
        frozen=True,
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    url: AnyHttpUrl
    expires_at: AwareDatetime
    headers: dict[str, str] = Field(default_factory=dict)


class MediaProcessingJob(BaseModel):
    """Снимок processing job Media."""

    model_config = ConfigDict(
        frozen=True,
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )

    class MediaAssetRef(BaseModel):
        model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

        id: UUID
        type: str

    id: UUID
    asset_id: UUID
    operation: str
    status: str
    result: dict[str, object] | None = None
    artifacts: tuple[MediaAssetRef, ...] = ()
    failure_code: str | None = None
    started_at: AwareDatetime | None = None
    finished_at: AwareDatetime | None = None
    cancellation_requested_at: AwareDatetime | None = None


class MediaJobResultSummary(BaseModel):
    """Типизированная проекция сводки ``MediaProcessingJob.result`` из ``dio.media.srv``."""

    model_config = ConfigDict(
        frozen=True,
        extra="ignore",
        alias_generator=to_camel,
        populate_by_name=True,
    )

    language: str | None = None
    duration_ms: NonNegativeInt | None = None
    partial: bool = False
    failed_inferences_count: NonNegativeInt = 0
    selection_budget_exhausted: bool = False
    transcript_asset_id: UUID | None = None
    timeline_asset_id: UUID | None = None
