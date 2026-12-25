from ..knowledge_base import KnowledgeBaseService
from .matcher import CatalogMatcher
from .models import RetrievalResult
from .normalizer import normalize_match_text, tokenize
from .ranking import select_candidate


class ProductRetriever:
    def __init__(self, knowledge_base: KnowledgeBaseService) -> None:
        self.knowledge_base = knowledge_base
        self._matcher = CatalogMatcher(knowledge_base)

    def retrieve(
        self,
        query: str,
        language: str | None = None,
    ) -> RetrievalResult:
        normalized_query = normalize_match_text(query)
        candidates, strategy_trace = self._matcher.match_with_trace(
            normalized_query,
            language,
        )
        return select_candidate(
            candidates,
            language,
            normalized_query=normalized_query,
            query_tokens=tokenize(normalized_query),
            evaluated_strategies=strategy_trace,
        )
