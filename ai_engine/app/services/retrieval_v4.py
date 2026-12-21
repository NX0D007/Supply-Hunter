"""Deterministic retrieval v4.

v4 wraps the frozen v3 retriever (``app.services.retrieval``) without changing
it. v3 always runs first on the original query; v4 only acts where v3 did not
reach a decision, with three explicit, deterministic rules:

1. Subsumed ambiguity: when v3 rejects a query as ambiguous only because the
   competing candidates' matched labels are contained in the best candidate's
   matched label ("wheat" inside "wheat flour"), the longer match is accepted.
   Genuine conflicts ("coton carton") stay ambiguous.
2. Hyphen split: when v3 finds no accepted or ambiguous match, the query is
   retried with hyphens and dashes replaced by spaces ("Pompe-Centrifuge").
3. Accent folding: when that also fails, query and catalog labels are compared
   with combining marks removed ("ble" -> "blé").

No stemming, translation, embeddings or learned components are involved.
Evaluators keep using v3 so frozen reports stay reproducible.
"""

import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Literal

from ..dataset_schemas import SUPPORTED_LANGUAGES, ProductKnowledge
from .knowledge_base import KnowledgeBaseService
from .retrieval.config import AMBIGUITY_MARGIN
from .retrieval.models import MatchCandidate, RankedCandidate, RetrievalResult, StrategyTrace
from .retrieval.normalizer import tokenize
from .retrieval.retriever import ProductRetriever


RETRIEVAL_VERSION = "v4"
QueryVariant = Literal["original", "hyphen_split", "accent_folded"]

_DASHES = re.compile(r"[-‐‑–—]")
_WHITESPACE = re.compile(r"\s+")
_DECIDED = ("accepted", "ambiguous")


def split_hyphens(query: str) -> str:
    return _WHITESPACE.sub(" ", _DASHES.sub(" ", query)).strip()


def fold_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", stripped)


@dataclass(frozen=True)
class RetrievalOutcome:
    result: RetrievalResult
    query_variant: QueryVariant
    subsumption_resolved: bool = False


class ProductRetrieverV4:
    version = RETRIEVAL_VERSION

    def __init__(self, knowledge_base: KnowledgeBaseService) -> None:
        self.knowledge_base = knowledge_base
        self._v3 = ProductRetriever(knowledge_base)
        self._originals = {product.product_id: product for product in knowledge_base.products}
        self._original_terms: dict[tuple[str, str], str] = {}
        folded_products = [self._fold_product(product) for product in knowledge_base.products]
        # Raises KnowledgeBaseLoadError if folding makes two products share a label,
        # consistent with how ambiguous exact labels are handled at load time.
        self._folded = ProductRetriever(KnowledgeBaseService(folded_products))

    def retrieve(self, query: str, language: str | None = None) -> RetrievalResult:
        """Same signature as v3, so it can replace v3 wherever a retriever is expected."""
        return self.retrieve_with_variant(query, language).result

    def retrieve_with_variant(self, query: str, language: str | None = None) -> RetrievalOutcome:
        original = self._v3.retrieve(query, language)
        resolved, subsumed = _resolve_subsumed_ambiguity(original)
        if resolved.decision_reason in _DECIDED:
            return RetrievalOutcome(resolved, "original", subsumed)

        split_query = split_hyphens(query)
        if split_query != query:
            split_result, subsumed = _resolve_subsumed_ambiguity(self._v3.retrieve(split_query, language))
            if split_result.decision_reason in _DECIDED:
                return RetrievalOutcome(split_result, "hyphen_split", subsumed)

        # Runs even when the query has no accents: the catalog label may ("ble" vs "blé").
        folded_result, subsumed = _resolve_subsumed_ambiguity(
            self._folded.retrieve(fold_accents(split_query), language)
        )
        if folded_result.decision_reason in _DECIDED:
            return RetrievalOutcome(self._restore(folded_result), "accent_folded", subsumed)

        return RetrievalOutcome(original, "original", False)

    # ----- accent folding -----

    def _fold_product(self, product: ProductKnowledge) -> ProductKnowledge:
        def fold_terms(terms_by_language: dict[str, list[str]]) -> dict[str, list[str]]:
            folded: dict[str, list[str]] = {}
            for language in SUPPORTED_LANGUAGES:
                folded[language] = []
                for term in terms_by_language.get(language, []):
                    folded_term = fold_accents(term)
                    self._original_terms.setdefault((product.product_id, folded_term), term)
                    folded[language].append(folded_term)
            return folded

        return product.model_copy(
            update={
                "canonical_name": fold_accents(product.canonical_name),
                "terminology": fold_terms(product.terminology),
                "synonyms": fold_terms(product.synonyms),
                "industry_terms": fold_terms(product.industry_terms),
            }
        )

    def _restore_candidate(self, candidate: MatchCandidate) -> MatchCandidate:
        product_id = candidate.product.product_id
        return replace(
            candidate,
            product=self._originals[product_id],
            matched_term=self._original_terms.get((product_id, candidate.matched_term), candidate.matched_term),
        )

    def _restore(self, result: RetrievalResult) -> RetrievalResult:
        restore = self._restore_candidate
        return replace(
            result,
            product=self._originals[result.product.product_id] if result.product else None,
            candidate=restore(result.candidate) if result.candidate else None,
            candidates=tuple(restore(candidate) for candidate in result.candidates),
            ranked_candidates=tuple(
                RankedCandidate(restore(ranked.candidate), ranked.adjusted_score)
                for ranked in result.ranked_candidates
            ),
            evaluated_strategies=tuple(
                StrategyTrace(trace.strategy, tuple(restore(c) for c in trace.candidates))
                for trace in result.evaluated_strategies
            ),
        )


def _contains_phrase(longer: tuple[str, ...], shorter: tuple[str, ...]) -> bool:
    width = len(shorter)
    return any(longer[index : index + width] == shorter for index in range(len(longer) - width + 1))


def _resolve_subsumed_ambiguity(result: RetrievalResult) -> tuple[RetrievalResult, bool]:
    if result.decision_reason != "ambiguous" or len(result.ranked_candidates) < 2:
        return result, False

    best = result.ranked_candidates[0]
    best_tokens = tokenize(best.candidate.matched_term)
    competitors = [
        ranked
        for ranked in result.ranked_candidates[1:]
        if ranked.candidate.match_type == best.candidate.match_type
        and best.adjusted_score - ranked.adjusted_score <= AMBIGUITY_MARGIN + 1e-9
    ]
    if not competitors:
        return result, False
    for ranked in competitors:
        tokens = tokenize(ranked.candidate.matched_term)
        if not (len(tokens) < len(best_tokens) and _contains_phrase(best_tokens, tokens)):
            return result, False

    return (
        replace(
            result,
            product=best.candidate.product,
            candidate=best.candidate,
            ambiguous=False,
            decision_reason="accepted",
        ),
        True,
    )
