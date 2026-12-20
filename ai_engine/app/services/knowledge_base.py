import json
import re
import unicodedata
from pathlib import Path

from pydantic import ValidationError

from ..dataset_schemas import CategoryDataset, ProductKnowledge, SUPPORTED_LANGUAGES


DATA_DIRECTORY = Path(__file__).resolve().parents[1] / "data"


class KnowledgeBaseLoadError(RuntimeError):
    pass


def _match_key(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


class KnowledgeBaseService:
    def __init__(self, products: list[ProductKnowledge]) -> None:
        self._products = products
        self._products_by_term: dict[str, ProductKnowledge] = {}
        product_ids: set[str] = set()

        for product in products:
            if product.product_id in product_ids:
                raise KnowledgeBaseLoadError(
                    f"Duplicate product ID in knowledge base: {product.product_id}"
                )
            product_ids.add(product.product_id)

            for language in SUPPORTED_LANGUAGES:
                for term in product.terminology[language] + product.synonyms[language]:
                    key = _match_key(term)
                    existing = self._products_by_term.get(key)
                    if existing is not None and existing.product_id != product.product_id:
                        raise KnowledgeBaseLoadError(
                            f"Ambiguous matching term in knowledge base: {term}"
                        )
                    self._products_by_term[key] = product

    @property
    def products(self) -> tuple[ProductKnowledge, ...]:
        return tuple(self._products)

    @classmethod
    def from_directory(cls, directory: Path = DATA_DIRECTORY) -> "KnowledgeBaseService":
        if not directory.is_dir():
            raise KnowledgeBaseLoadError(f"Knowledge-base directory not found: {directory}")

        files = sorted(directory.glob("*.json"))
        if not files:
            raise KnowledgeBaseLoadError(f"No knowledge-base JSON files found in: {directory}")

        products: list[ProductKnowledge] = []
        for path in files:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                dataset = CategoryDataset.model_validate(payload)
            except (OSError, json.JSONDecodeError, ValidationError) as error:
                raise KnowledgeBaseLoadError(
                    f"Invalid knowledge-base dataset {path.name}: {error}"
                ) from error

            for product in dataset.products:
                if product.category != dataset.category:
                    raise KnowledgeBaseLoadError(
                        f"Product {product.product_id} category does not match {path.name}"
                    )
                products.append(product)

        return cls(products)

    def find_product(self, product_name: str) -> ProductKnowledge | None:
        return self._products_by_term.get(_match_key(product_name))

    def get_synonyms(
        self,
        product: ProductKnowledge,
        language: str | None = None,
    ) -> list[tuple[str, str]]:
        languages = (language,) if language in SUPPORTED_LANGUAGES else (
            SUPPORTED_LANGUAGES if language is None else ()
        )
        suggestions: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()

        for selected_language in languages:
            for term in product.synonyms[selected_language]:
                key = (selected_language, _match_key(term))
                if key not in seen:
                    suggestions.append((selected_language, term))
                    seen.add(key)

        return suggestions
