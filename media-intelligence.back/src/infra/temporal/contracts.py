from typing import Literal

from uuid import UUID

from pydantic import BaseModel, ConfigDict, NonNegativeInt


class PreparationWorkflowInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    preparation_id: UUID


class BuildSubtitlesActivityInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    preparation_id: UUID
    timeline_revision_id: UUID


class BuildChaptersActivityInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    preparation_id: UUID
    timeline_revision_id: UUID
    duration_ms: NonNegativeInt = 0


class FailPreparationActivityInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    preparation_id: UUID
    failure_code: str


class SubtitleTranslationWorkflowInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    track_id: UUID
    source_track_id: UUID
    language: str


class AnalysisWorkflowInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    analysis_run_id: UUID


class MediaJobSignal(BaseModel):
    model_config = ConfigDict(frozen=True)

    job_id: UUID
    asset_id: UUID
    operation: str
    status: Literal["succeeded", "failed", "cancelled"]
    failure_code: str | None = None


__all__ = [
    "AnalysisWorkflowInput",
    "BuildChaptersActivityInput",
    "BuildSubtitlesActivityInput",
    "FailPreparationActivityInput",
    "MediaJobSignal",
    "PreparationWorkflowInput",
    "SubtitleTranslationWorkflowInput",
]
