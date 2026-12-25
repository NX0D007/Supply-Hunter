import pytest
from pydantic import ValidationError

from app.schemas import OptimizeRequest
from app.services.query_optimizer import optimize_product_name


def test_extracts_product_words_without_inventing_terms() -> None:
    result = optimize_product_name("Recyclable cardboard packaging")

    assert result.normalized_product == "Recyclable cardboard packaging"
    assert result.extracted_terms == ["Recyclable", "cardboard", "packaging"]
    assert result.language is None
    assert result.method == "deterministic_baseline"


def test_normalizes_extra_whitespace() -> None:
    result = optimize_product_name("  recyclable \t cardboard\n packaging  ")

    assert result.normalized_product == "recyclable cardboard packaging"
    assert result.extracted_terms == ["recyclable", "cardboard", "packaging"]


def test_extracts_words_while_ignoring_surrounding_punctuation() -> None:
    result = optimize_product_name("Eco-friendly, 100% cotton!")

    assert result.normalized_product == "Eco-friendly, 100% cotton!"
    assert result.extracted_terms == ["Eco-friendly", "100", "cotton"]


def test_removes_duplicate_terms_without_changing_first_occurrence() -> None:
    result = optimize_product_name("Box, box, BOX")

    assert result.extracted_terms == ["Box"]


@pytest.mark.parametrize(
    "product_name",
    ["", "  \t\n  "],
)
def test_empty_product_name_is_rejected_by_request_schema(product_name: str) -> None:
    with pytest.raises(ValidationError):
        OptimizeRequest(product_name=product_name)


def test_invalid_language_code_is_rejected() -> None:
    with pytest.raises(ValidationError, match="language code"):
        OptimizeRequest(product_name="cardboard packaging", language="english")
