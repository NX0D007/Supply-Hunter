from app.services.knowledge_base import KnowledgeBaseService
from app.services.optimization_service import optimize_with_knowledge_base


def test_known_product_keeps_user_terms_and_returns_curated_synonyms() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    result = optimize_with_knowledge_base("paperboard", "en", knowledge_base)

    assert result.normalized_product == "paperboard"
    assert result.extracted_terms == ["paperboard"]
    assert result.detected_category == "Packaging"
    assert result.suggestions[0].model_dump() == {
        "term": "cardboard",
        "language": "en",
        "source": "curated_synonym",
    }


def test_arabic_product_match_returns_arabic_alias() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    result = optimize_with_knowledge_base(
        "لوحة الدوائر المطبوعة",
        "ar",
        knowledge_base,
    )

    assert result.normalized_product == "لوحة الدوائر المطبوعة"
    assert result.extracted_terms == ["لوحة", "الدوائر", "المطبوعة"]
    assert result.detected_category == "Electronics"
    assert [suggestion.term for suggestion in result.suggestions] == ["دائرة مطبوعة"]


def test_unknown_product_keeps_baseline_and_has_no_suggestions() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    result = optimize_with_knowledge_base("unlisted rare alloy", "en", knowledge_base)

    assert result.extracted_terms == ["unlisted", "rare", "alloy"]
    assert result.detected_category is None
    assert result.suggestions == []


def test_unsupported_language_keeps_category_but_has_no_suggestions() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    result = optimize_with_knowledge_base("paperboard", "de", knowledge_base)

    assert result.detected_category == "Packaging"
    assert result.suggestions == []
    assert result.warnings
