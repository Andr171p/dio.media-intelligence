"""Гибко настраиваемая схема анализа."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class AnalysisField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    title: str
    description: str

    type: Literal["string", "integer", "number", "boolean"]

    nullable: bool = False
    choices: list[str] = Field(default_factory=list)


class AnalysisSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    title: str
    instruction: str

    fields: list[AnalysisField]

    require_evidence: list[str]

    max_items: PositiveInt = 20
    view: str = "cards"


class AnalysisDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format_version: str

    key: str
    title: str
    objective: str

    inputs: list[str]
    sections: list[AnalysisSection]
