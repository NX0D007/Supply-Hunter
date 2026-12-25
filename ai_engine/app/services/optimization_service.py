import unicodedata

from ..dataset_schemas import ProductKnowledge, SUPPORTED_LANGUAGES
from ..schemas import (
    EquivalentTerm,
    OptimizeResponse,
    OptimizeSuggestion,
    RetrievalCandidate,
    RetrievalSummary,
)
from .knowledge_base import KnowledgeBaseService
from .query_optimizer import optimize_product_name
from .retrieval.models import RetrievalResult
from .retrieval.retriever import ProductRetriever
from .retrieval_v4 import ProductRetrieverV4


MAX_REPORTED_CANDIDATES = 3


def _term_key(term: str) -> str:
    return unicodedata.normalize("NFC", term).casefold()


def optimize_with_knowledge_base(
    product_name: str,
    language: str | None,
    knowledge_base: KnowledgeBaseService,
) -> OptimizeResponse:
    baseline = optimize_product_name(product_name, language)
    product = knowledge_base.find_product(baseline.normalized_product)
    return _build_response(baseline, language, knowledge_base, product)


def optimize_with_retriever(
    product_name: str,
    language: str | None,
    retriever: ProductRetriever | ProductRetrieverV4,
) -> OptimizeResponse:
    baseline = optimize_product_name(product_name, language)
    if isinstance(retriever, ProductRetrieverV4):
        outcome = retriever.retrieve_with_variant(baseline.normalized_product, language)
        retrieval = outcome.result
        summary = _summarize_retrieval(retrieval).model_copy(
            update={
                "retrieval_version": "v4",
                "query_variant": outcome.query_variant,
                "subsumption_resolved": outcome.subsumption_resolved,
            }
        )
    else:
        retrieval = retriever.retrieve(baseline.normalized_product, language)
        summary = _summarize_retrieval(retrieval)
    return _build_response(
        baseline,
        language,
        retriever.knowledge_base,
        retrieval.product,
        retrieval_summary=summary,
    )


def _build_response(
    baseline: OptimizeResponse,
    language: str | None,
    knowledge_base: KnowledgeBaseService,
    product: ProductKnowledge | None,
    retrieval_summary: RetrievalSummary | None = None,
) -> OptimizeResponse:
    warnings: list[str] = []

    if language is not None and language not in SUPPORTED_LANGUAGES:
        warnings.append(
            f"Curated suggestions are available only in: {', '.join(SUPPORTED_LANGUAGES)}."
        )

    suggestions: list[OptimizeSuggestion] = []
    seen: set[tuple[str, str]] = {
        (language_code, _term_key(term))
        for language_code in SUPPORTED_LANGUAGES
        for term in [baseline.normalized_product, *baseline.extracted_terms]
    }

    equivalent_terms: list[EquivalentTerm] = []
    if product is not None and (language is None or language in SUPPORTED_LANGUAGES):
        for suggestion_language, term in knowledge_base.get_synonyms(
            product,
            language,
        ):
            key = (suggestion_language, _term_key(term))
            if key not in seen:
                suggestions.append(
                    OptimizeSuggestion(term=term, language=suggestion_language)
                )
                seen.add(key)

        for term_language, term in _terminology_in_language_order(product, language):
            key = (term_language, _term_key(term))
            if key not in seen:
                equivalent_terms.append(
                    EquivalentTerm(term=term, language=term_language)
                )
                seen.add(key)

    return OptimizeResponse(
        normalized_product=baseline.normalized_product,
        extracted_terms=baseline.extracted_terms,
        language=baseline.language,
        method=baseline.method,
        detected_category=product.category if product else None,
        suggestions=suggestions,
        warnings=warnings,
        equivalent_terms=equivalent_terms,
        retrieval=retrieval_summary,
    )


def _terminology_in_language_order(
    product: ProductKnowledge,
    language: str | None,
) -> list[tuple[str, str]]:
    """Curated terminology across all supported languages, requested language first."""
    ordered_languages = sorted(
        SUPPORTED_LANGUAGES,
        key=lambda code: (code != language, SUPPORTED_LANGUAGES.index(code)),
    )
    return [
        (code, term)
        for code in ordered_languages
        for term in product.terminology.get(code, [])
    ]


def _summarize_retrieval(result: RetrievalResult) -> RetrievalSummary:
    """Expose the retriever's decision without changing how it is made."""
    candidates = [
        RetrievalCandidate(
            product_id=ranked.candidate.product.product_id,
            canonical_name=ranked.candidate.product.canonical_name,
            category=ranked.candidate.product.category,
            matched_term=ranked.candidate.matched_term,
            match_type=ranked.candidate.match_type,
            ranking_score=ranked.adjusted_score,
        )
        for ranked in result.ranked_candidates[:MAX_REPORTED_CANDIDATES]
    ]
    accepted = result.decision_reason == "accepted" and result.product is not None
    top = candidates[0] if accepted and candidates else None
    return RetrievalSummary(
        status=result.decision_reason,
        product_id=result.product.product_id if accepted else None,
        canonical_name=result.product.canonical_name if accepted else None,
        verification_status=result.product.verification_status if accepted else None,
        matched_term=top.matched_term if top else None,
        match_type=top.match_type if top else None,
        ranking_score=top.ranking_score if top else None,
        threshold=result.threshold,
        score_margin=result.score_margin,
        candidates=candidates,
    )
