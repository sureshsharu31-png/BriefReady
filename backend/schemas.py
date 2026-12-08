from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


# ==========================================
# GEMINI OUTPUT (untrusted candidates)
# ==========================================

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
    # Domain-specific blockers the model suggests for non-web projects.
    proposed_blockers: list[str] = Field(default_factory=list)


# ==========================================
# SHARED ENUMS
# ==========================================

RiskLevel = Literal["high", "med", "low"]

UnclearStatus = Literal[
    # Two requirements state different, mutually exclusive choices.
    "conflict",
    # The quote is not present in the client request.
    "unverified",
    # Hedged or marked uncertain by the client.
    "downgraded_hedged",
    # Contains vague wording ("modern", "simple", "ASAP", ...).
    "downgraded_vague",
    # Gemini and the clause guard disagree about what the text means.
    "guard_disagreement",
    # "X, not Y" where the extracted item is the rejected fragment.
    "negated_fragment",
]


# ==========================================
# FINAL VERIFIED BRIEF
# ==========================================

class ConfirmedItem(StrictModel):
    item: str
    source_quote: str
    # Start and end are UTF-16 code-unit offsets, matching JavaScript's
    # String.prototype.slice so emoji-containing requests highlight correctly.
    span: tuple[int, int]


class UnclearItem(StrictModel):
    item: str
    source_quote: str
    span: tuple[int, int]
    status: UnclearStatus
    risk: RiskLevel
    note: str = ""
    vague_terms: list[str] = Field(default_factory=list)


class MissingItem(StrictModel):
    field: str
    status: Literal["To be confirmed"] = "To be confirmed"
    risk: RiskLevel


class ExcludedItem(StrictModel):
    item: str
    source_quote: str
    # Why the item is treated as an exclusion (always guard-verified).
    reason: str = ""


class DefinitionOfDone(StrictModel):
    criterion: str
    status: Literal["Confirmed", "Proposed (Needs Approval)"]


class ProposedBlocker(StrictModel):
    item: str
    reason: str = ""
    risk: RiskLevel = "med"
    # Fixed here, never supplied by the model: a proposed blocker can never be
    # promoted to confirmed scope without the client agreeing to it.
    status: Literal["Proposed (Needs Approval)"] = "Proposed (Needs Approval)"


class ClientQuestion(StrictModel):
    # 1 = conflict, 2 = unclear, 3 = missing.
    priority: int = Field(ge=1, le=3)
    category: Literal[
        "Conflict",
        "Scope",
        "Timeline",
        "Content",
        "Style",
        "Other",
    ]
    question: str
    reason: str = ""


class MaskingSummary(StrictModel):
    email: int = 0
    phone: int = 0
    upi: int = 0
    total: int = 0


class BriefResponse(StrictModel):
    confirmed: list[ConfirmedItem] = Field(default_factory=list)
    unclear: list[UnclearItem] = Field(default_factory=list)
    missing: list[MissingItem] = Field(default_factory=list)
    excluded: list[ExcludedItem] = Field(default_factory=list)
    definition_of_done: list[DefinitionOfDone] = Field(
        default_factory=list
    )
    proposed_blockers: list[ProposedBlocker] = Field(default_factory=list)
    questions: list[ClientQuestion] = Field(default_factory=list)
    masking: MaskingSummary = Field(default_factory=MaskingSummary)
