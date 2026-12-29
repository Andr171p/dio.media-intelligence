from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SubtitleTranslationWorkflowInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    recording_id: UUID
    track_id: UUID
    source_track_id: UUID
    language: str


class AnalysisWorkflowInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    analysis_run_id: UUID


__all__ = ["AnalysisWorkflowInput", "SubtitleTranslationWorkflowInput"]
