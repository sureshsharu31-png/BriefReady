from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


# Gemini output: untrusted extraction candidates
class ExtractedRequirement(StrictModel):
    item: str = Field(min_length=1)
    source_quote: str = Field(min_length=1)
    kind: Literal["requirement", "unclear", "excluded"]


class GeminiExtraction(StrictModel):
    requirements: list[ExtractedRequirement] = Field(
        default_factory=list
    )
    missing: list[str] = Field(default_factory=list)
    proposed_dod: list[str] = Field(default_factory=list)


# Final verified brief models
class ConfirmedItem(StrictModel):
    item: str
    source_quote: str
    span: tuple[int, int]


class UnclearItem(StrictModel):
    item: str
    source_quote: str
    span: tuple[int, int]
    status: Literal[
        "downgraded_hedged",
        "conflict",
        "unverified"
    ]
    risk: Literal["high", "med", "low"]


class MissingItem(StrictModel):
    field: str
    status: Literal["To be confirmed"] = "To be confirmed"
    risk: Literal["high", "med", "low"]


class ExcludedItem(StrictModel):
    item: str
    source_quote: str


class DefinitionOfDone(StrictModel):
    criterion: str
    status: Literal[
        "Confirmed",
        "Proposed (Needs Approval)"
    ]


class ClientQuestion(StrictModel):
    tier: int = Field(ge=1, le=4)
    category: Literal[
        "Scope",
        "Timeline",
        "Content",
        "Style"
    ]
    question: str


class BriefResponse(StrictModel):
    confirmed: list[ConfirmedItem] = Field(default_factory=list)
    unclear: list[UnclearItem] = Field(default_factory=list)
    missing: list[MissingItem] = Field(default_factory=list)
    excluded: list[ExcludedItem] = Field(default_factory=list)
    definition_of_done: list[DefinitionOfDone] = Field(
        default_factory=list
    )
    questions: list[ClientQuestion] = Field(default_factory=list)