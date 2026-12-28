from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from src.domain import EffortTier


class RequestPreparationDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    effort: EffortTier | None = Field(default=EffortTier.BALANCED, description="Режим анализа и качества подготовки")
