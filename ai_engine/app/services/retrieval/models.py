from dataclasses import dataclass
from typing import Literal

from ...dataset_schemas import ProductKnowledge


MatchType = Literal["exact", "phrase", "token", "fuzzy"]
LabelSource = Literal["terminology", "synonym", "industry_term"]
DecisionReason = Literal["accepted", "ambiguous", "below_threshold", "no_candidate"]


@dataclass(frozen=True)
class CatalogLabel:
    product: ProductKnowledge
    term: str
    language: str
    source: LabelSource
    normalized_term: str
    tokens: tuple[str, ...]


@dataclass(frozen=True)
class MatchCandidate:
    product: ProductKnowledge
    matched_term: str
    language: str
    source: LabelSource
    match_type: MatchType
    score: float


@dataclass(frozen=True)
class StrategyTrace:
    strategy: MatchType
    candidates: tuple[MatchCandidate, ...]


@dataclass(frozen=True)
class RankedCandidate:
    candidate: MatchCandidate
    adjusted_score: float


@dataclass(frozen=True)
class RetrievalResult:
    product: ProductKnowledge | None
    candidate: MatchCandidate | None
    candidates: tuple[MatchCandidate, ...]
    ambiguous: bool
    normalized_query: str = ""
    query_tokens: tuple[str, ...] = ()
    evaluated_strategies: tuple[StrategyTrace, ...] = ()
    ranked_candidates: tuple[RankedCandidate, ...] = ()
    decision_reason: DecisionReason = "no_candidate"
    threshold: float = 0.80
    language_bonus: float = 0.0
    score_margin: float | None = None
