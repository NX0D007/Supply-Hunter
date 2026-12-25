import json
import unicodedata

import pytest

from app.services.knowledge_base import KnowledgeBaseLoadError, KnowledgeBaseService


def _minimal_dataset() -> dict:
    return {
        "schema_version": 1,
        "category": "Test",
        "products": [
            {
                "product_id": "test-widget",
                "canonical_name": "widget",
                "category": "Test",
                "terminology": {
                    "fr": ["objet"],
                    "en": ["widget"],
                    "ar": ["أداة"],
                },
                "synonyms": {"fr": [], "en": ["widget alias"], "ar": []},
                "industry_terms": {"fr": [], "en": [], "ar": []},
                "source_references": [
                    {
                        "name": "Test glossary",
                        "url": "https://example.org/glossary",
                        "supports": ["terminology.en"],
                    }
                ],
                "verification_status": "source_checked",
                "review_notes": "Test data only; not a production product entry.",
            }
        ],
    }


def test_loads_all_curated_category_files() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    assert len(knowledge_base.products) == 20
    assert {product.category for product in knowledge_base.products} == {
        "Textiles",
        "Electronics",
        "Food and agriculture",
        "Packaging",
        "Chemicals",
        "Industrial equipment",
    }


def test_invalid_dataset_entry_fails_loading(tmp_path) -> None:
    dataset = _minimal_dataset()
    dataset["products"][0]["synonyms"].pop("ar")
    (tmp_path / "invalid.json").write_text(
        json.dumps(dataset, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(KnowledgeBaseLoadError, match="invalid.json"):
        KnowledgeBaseService.from_directory(tmp_path)


def test_empty_dataset_term_fails_loading(tmp_path) -> None:
    dataset = _minimal_dataset()
    dataset["products"][0]["terminology"]["fr"] = ["   "]
    (tmp_path / "empty-term.json").write_text(
        json.dumps(dataset, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(KnowledgeBaseLoadError, match="empty-term.json"):
        KnowledgeBaseService.from_directory(tmp_path)


def test_exact_product_match_is_case_insensitive() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    product = knowledge_base.find_product("PAPERBOARD")

    assert product is not None
    assert product.product_id == "packaging-paperboard"


def test_synonym_retrieval_returns_only_requested_language() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    product = knowledge_base.find_product("printed circuit board")
    assert product is not None

    assert knowledge_base.get_synonyms(product, "en") == [("en", "PCB")]
    assert knowledge_base.get_synonyms(product, "ar") == [("ar", "دائرة مطبوعة")]
    assert knowledge_base.get_synonyms(product, "fr") == []


def test_translated_terminology_is_not_returned_as_a_synonym() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    product = knowledge_base.find_product("wheat")
    assert product is not None

    assert knowledge_base.get_synonyms(product, "fr") == []


def test_unknown_product_does_not_match() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    assert knowledge_base.find_product("unlisted rare alloy") is None


def test_arabic_product_label_matches_and_preserves_characters() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()

    product = knowledge_base.find_product("لوحة الدوائر المطبوعة")

    assert product is not None
    assert product.category == "Electronics"
    assert product.terminology["ar"][0] == "لوحة الدوائر المطبوعة"


def test_accented_french_label_matches_and_unicode_is_normalized() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    decomposed_label = unicodedata.normalize("NFD", "circuit imprimé")

    product = knowledge_base.find_product(decomposed_label)

    assert product is not None
    assert product.category == "Electronics"


def test_duplicate_synonyms_are_deduplicated() -> None:
    knowledge_base = KnowledgeBaseService.from_directory()
    product = knowledge_base.find_product("paperboard")
    assert product is not None
    duplicated_product = product.model_copy(
        update={
            "synonyms": {
                **product.synonyms,
                "en": ["cardboard", "Cardboard"],
            }
        }
    )
    knowledge_base = KnowledgeBaseService([duplicated_product])

    assert knowledge_base.get_synonyms(duplicated_product, "en") == [
        ("en", "cardboard")
    ]
