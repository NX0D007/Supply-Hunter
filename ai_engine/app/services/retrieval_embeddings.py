import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from ..dataset_schemas import SUPPORTED_LANGUAGES
from .knowledge_base import KnowledgeBaseService


MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Turns texts into vectors: texts with a similar meaning get similar vectors
Embed = Callable[[list[str]], Iterable[Sequence[float]]]


@dataclass(frozen=True)
class EmbeddingMatch:
    product_id: str
    matched_term: str
    similarity: float


def load_model(name: str = MODEL_NAME) -> Embed:
    # Imported here because the API and the rules work without this package
    from fastembed import TextEmbedding

    return TextEmbedding(name).embed


def _unit_vector(vector: Sequence[float]) -> list[float]:
    values = [float(value) for value in vector]
    length = math.sqrt(math.fsum(value * value for value in values))
    if length == 0:
        raise ValueError("The model returned an empty vector.")
    return [value / length for value in values]


def _dot(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


class EmbeddingRetriever:
    """Finds the catalog product whose name is closest in meaning to a query."""

    def __init__(self, knowledge_base: KnowledgeBaseService, embed: Embed) -> None:
        self._embed = embed
        labels = {
            (product.product_id, term)
            for product in knowledge_base.products
            for names in (product.terminology, product.synonyms)
            for language in SUPPORTED_LANGUAGES
            for term in names[language]
        }
        self._labels = sorted(labels)
        self._vectors = self._encode([term for _, term in self._labels])

    def _encode(self, texts: list[str]) -> list[list[float]]:
        return [_unit_vector(vector) for vector in self._embed(texts)]

    def rank(self, query: str) -> list[EmbeddingMatch]:
        """Every product once, from the closest to the furthest."""
        [query_vector] = self._encode([query])
        best: dict[str, EmbeddingMatch] = {}
        for (product_id, term), vector in zip(self._labels, self._vectors, strict=True):
            # Both vectors have length 1, so their dot product is the cosine similarity
            similarity = _dot(query_vector, vector)
            if product_id not in best or similarity > best[product_id].similarity:
                best[product_id] = EmbeddingMatch(product_id, term, similarity)
        return sorted(best.values(), key=lambda match: match.similarity, reverse=True)

    def closest(self, query: str) -> EmbeddingMatch:
        """Best product, however weak the match is: the caller applies a threshold."""
        return self.rank(query)[0]
