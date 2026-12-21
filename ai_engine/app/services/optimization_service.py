import unicodedata

from ..dataset_schemas import ProductKnowledge, SUPPORTED_LANGUAGES
from ..schemas import OptimizeResponse, OptimizeSuggestion
from .knowledge_base import KnowledgeBaseService
from .query_optimizer import optimize_product_name
from .retrieval.retriever import ProductRetriever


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
    retriever: ProductRetriever,
) -> OptimizeResponse:
    baseline = optimize_product_name(product_name, language)
    retrieval = retriever.retrieve(baseline.normalized_product, language)
    return _build_response(
        baseline,
        language,
        retriever.knowledge_base,
        retrieval.product,
    )


def _build_response(
    baseline: OptimizeResponse,
    language: str | None,
    knowledge_base: KnowledgeBaseService,
    product: ProductKnowledge | None,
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

    return OptimizeResponse(
        normalized_product=baseline.normalized_product,
        extracted_terms=baseline.extracted_terms,
        language=baseline.language,
        method=baseline.method,
        detected_category=product.category if product else None,
        suggestions=suggestions,
        warnings=warnings,
    )
