from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class SubtaskProgress(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    status: str
    completed: int | None = None
    total: int | None = None


class ProgressSnapshot(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    entity_type: str
    entity_id: UUID
    status: str
    stage: str
    percent: int = Field(ge=0, le=100)
    message: str
    subtasks: dict[str, SubtaskProgress] = Field(default_factory=dict)
    updated_at: AwareDatetime


__all__ = ["ProgressSnapshot", "SubtaskProgress"]
