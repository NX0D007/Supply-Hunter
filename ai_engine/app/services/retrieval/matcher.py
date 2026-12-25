from collections import Counter
from collections.abc import Callable

from ...dataset_schemas import SUPPORTED_LANGUAGES, ProductKnowledge
from ..knowledge_base import KnowledgeBaseService
from .config import (
    FUZZY_MAX_EDIT_DISTANCE,
    FUZZY_MIN_TOKEN_LENGTH,
    PHRASE_SCORE_BASE,
    SCORE_COVERAGE_WEIGHT,
    STRATEGY_ORDER,
    TOKEN_SCORE_BASE,
)
from .models import (
    CatalogLabel,
    LabelSource,
    MatchCandidate,
    MatchType,
    StrategyTrace,
)
from .normalizer import levenshtein_distance, normalize_match_text, tokenize


class CatalogMatcher:
    def __init__(self, knowledge_base: KnowledgeBaseService) -> None:
        self._labels = self._build_labels(knowledge_base.products)
        self._exact_labels: dict[str, list[CatalogLabel]] = {}
        for label in self._labels:
            self._exact_labels.setdefault(label.normalized_term, []).append(label)

    @staticmethod
    def _build_labels(products: tuple[ProductKnowledge, ...]) -> tuple[CatalogLabel, ...]:
        labels: list[CatalogLabel] = []
        seen: set[tuple[str, str, str, str]] = set()

        for product in products:
            for language in SUPPORTED_LANGUAGES:
                label_sources: tuple[
                    tuple[dict[str, list[str]], LabelSource], ...
                ] = (
                    (product.terminology, "terminology"),
                    (product.synonyms, "synonym"),
                    (product.industry_terms, "industry_term"),
                )
                for terms_by_language, source in label_sources:
                    for term in terms_by_language[language]:
                        normalized_term = normalize_match_text(term)
                        key = (product.product_id, language, source, normalized_term)
                        if key in seen:
                            continue
                        seen.add(key)
                        labels.append(
                            CatalogLabel(
                                product=product,
                                term=term,
                                language=language,
                                source=source,
                                normalized_term=normalized_term,
                                tokens=tokenize(term),
                            )
                        )
        return tuple(labels)

    def match(self, query: str, language: str | None = None) -> tuple[MatchCandidate, ...]:
        candidates, _ = self.match_with_trace(query, language)
        return candidates

    def match_with_trace(
        self,
        query: str,
        language: str | None = None,
    ) -> tuple[tuple[MatchCandidate, ...], tuple[StrategyTrace, ...]]:
        normalized_query = normalize_match_text(query)
        query_tokens = tokenize(query)
        if not normalized_query or not query_tokens:
            return (), ()

        strategy_matchers: tuple[
            tuple[MatchType, Callable[[], list[MatchCandidate]]], ...
        ] = (
            (STRATEGY_ORDER[0], lambda: self._exact_matches(normalized_query)),
            (STRATEGY_ORDER[1], lambda: self._phrase_matches(query_tokens)),
            (STRATEGY_ORDER[2], lambda: self._token_matches(query_tokens)),
        )
        traces: list[StrategyTrace] = []
        first_candidates: tuple[MatchCandidate, ...] = ()
        for strategy, matcher in strategy_matchers:
            candidates = self._best_per_product(matcher(), language)
            traces.append(StrategyTrace(strategy, candidates))
            if candidates and not first_candidates:
                first_candidates = candidates

        candidates = self._best_per_product(self._fuzzy_matches(query_tokens), language)
        traces.append(StrategyTrace(STRATEGY_ORDER[-1], candidates))
        if candidates and not first_candidates:
            first_candidates = candidates
        return first_candidates, tuple(traces)

    def _exact_matches(self, normalized_query: str) -> list[MatchCandidate]:
        return [
            self._candidate(label, "exact", 1.0)
            for label in self._exact_labels.get(normalized_query, [])
        ]

    def _phrase_matches(self, query_tokens: tuple[str, ...]) -> list[MatchCandidate]:
        matches: list[MatchCandidate] = []
        for label in self._labels:
            if not label.tokens or len(label.tokens) > len(query_tokens):
                continue
            if _contains_phrase(query_tokens, label.tokens):
                ratio = len(label.tokens) / len(query_tokens)
                score = PHRASE_SCORE_BASE + SCORE_COVERAGE_WEIGHT * ratio
                matches.append(self._candidate(label, "phrase", score))
        return matches

    def _token_matches(self, query_tokens: tuple[str, ...]) -> list[MatchCandidate]:
        query_counts = Counter(query_tokens)
        matches: list[MatchCandidate] = []
        for label in self._labels:
            if len(label.tokens) < 2:
                continue
            label_counts = Counter(label.tokens)
            if any(query_counts[token] < count for token, count in label_counts.items()):
                continue
            ratio = len(label.tokens) / len(query_tokens)
            score = TOKEN_SCORE_BASE + SCORE_COVERAGE_WEIGHT * ratio
            matches.append(self._candidate(label, "token", score))
        return matches

    def _fuzzy_matches(self, query_tokens: tuple[str, ...]) -> list[MatchCandidate]:
        matches: list[MatchCandidate] = []
        for label in self._labels:
            if not label.tokens:
                continue
            similarities = _match_token_similarities(label.tokens, query_tokens)
            if similarities is None:
                continue
            score = sum(similarities) / len(similarities)
            matches.append(self._candidate(label, "fuzzy", score))
        return matches

    @staticmethod
    def _candidate(
        label: CatalogLabel,
        match_type: MatchType,
        score: float,
    ) -> MatchCandidate:
        return MatchCandidate(
            product=label.product,
            matched_term=label.term,
            language=label.language,
            source=label.source,
            match_type=match_type,
            score=round(score, 6),
        )

    @staticmethod
    def _best_per_product(
        candidates: list[MatchCandidate],
        language: str | None,
    ) -> tuple[MatchCandidate, ...]:
        best: dict[str, MatchCandidate] = {}
        for candidate in candidates:
            current = best.get(candidate.product.product_id)
            candidate_key = _candidate_key(candidate, language)
            if current is None or candidate_key < _candidate_key(current, language):
                best[candidate.product.product_id] = candidate
        return tuple(best.values())


def _contains_phrase(query_tokens: tuple[str, ...], phrase_tokens: tuple[str, ...]) -> bool:
    width = len(phrase_tokens)
    return any(
        query_tokens[index : index + width] == phrase_tokens
        for index in range(len(query_tokens) - width + 1)
    )


def _match_token_similarities(
    label_tokens: tuple[str, ...],
    query_tokens: tuple[str, ...],
) -> list[float] | None:
    unused_query_tokens = list(query_tokens)
    similarities: list[float] = []

    for label_token in label_tokens:
        if label_token in unused_query_tokens:
            unused_query_tokens.remove(label_token)
            similarities.append(1.0)
            continue
        if len(label_token) < FUZZY_MIN_TOKEN_LENGTH:
            return None

        best_match: tuple[int, int, float] | None = None
        for index, query_token in enumerate(unused_query_tokens):
            if len(query_token) < FUZZY_MIN_TOKEN_LENGTH:
                continue
            distance = levenshtein_distance(label_token, query_token)
            if distance > FUZZY_MAX_EDIT_DISTANCE:
                continue
            similarity = 1 - distance / max(len(label_token), len(query_token))
            candidate = (distance, index, similarity)
            if best_match is None or candidate < best_match:
                best_match = candidate

        if best_match is None:
            return None
        _, index, similarity = best_match
        unused_query_tokens.pop(index)
        similarities.append(similarity)
    return similarities


def _candidate_key(
    candidate: MatchCandidate,
    language: str | None,
) -> tuple[float, int, int, str, str]:
    language_penalty = 0 if language == candidate.language else 1
    return (
        -candidate.score,
        language_penalty,
        -len(tokenize(candidate.matched_term)),
        candidate.product.product_id,
        candidate.matched_term,
    )
