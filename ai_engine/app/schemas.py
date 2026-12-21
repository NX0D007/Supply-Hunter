import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class OptimizeSuggestion(BaseModel):
    term: str
    language: str
    source: Literal["curated_synonym"] = "curated_synonym"


class OptimizeRequest(BaseModel):
    product_name: str = Field(min_length=1, max_length=1000)
    language: str | None = Field(default=None, min_length=2, max_length=35)
    include_retrieval: bool = Field(
        default=False,
        description=(
            "Opt-in: also return the retrieval decision and cross-language "
            "equivalent terms. Default responses are unchanged."
        ),
    )

    @field_validator("product_name", mode="before")
    @classmethod
    def normalize_product_name(cls, value: object) -> object:
        if isinstance(value, str):
            return re.sub(r"\s+", " ", value).strip()
        return value

    @field_validator("language", mode="before")
    @classmethod
    def normalize_language(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().lower()
            if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", value):
                raise ValueError("language must be a language code such as 'en' or 'fr-CA'")
        return value


RetrievalStatus = Literal["accepted", "ambiguous", "below_threshold", "no_candidate"]
RetrievalMatchType = Literal["exact", "phrase", "token", "fuzzy"]


class EquivalentTerm(BaseModel):
    """Curated catalog terminology for the matched product, in any supported language."""

    term: str
    language: str
    source: Literal["curated_terminology"] = "curated_terminology"


class RetrievalCandidate(BaseModel):
    product_id: str
    canonical_name: str
    category: str
    matched_term: str
    match_type: RetrievalMatchType
    ranking_score: float = Field(
        description="Deterministic ranking heuristic, not a calibrated probability.",
    )


class RetrievalSummary(BaseModel):
    status: RetrievalStatus
    product_id: str | None = None
    canonical_name: str | None = None
    verification_status: Literal["source_checked", "needs_native_review"] | None = None
    matched_term: str | None = None
    match_type: RetrievalMatchType | None = None
    ranking_score: float | None = None
    threshold: float
    score_margin: float | None = None
    candidates: list[RetrievalCandidate] = Field(default_factory=list)
    retrieval_version: Literal["v3", "v4"] = "v3"
    query_variant: Literal["original", "hyphen_split", "accent_folded"] = "original"
    subsumption_resolved: bool = Field(
        default=False,
        description="v4: an ambiguity was resolved because the longer matched phrase contains the others.",
    )


class OptimizeResponse(BaseModel):
    normalized_product: str
    extracted_terms: list[str]
    language: str | None
    method: Literal["deterministic_baseline"]
    detected_category: str | None = None
    suggestions: list[OptimizeSuggestion] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    equivalent_terms: list[EquivalentTerm] = Field(default_factory=list)
    retrieval: RetrievalSummary | None = None
