from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool, model_validator

from app.services.knowledge_base import KnowledgeBaseService


class BuyerQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    query: str
    language: Literal["fr", "en", "ar"]
    # catalog: a catalog product; trap: mentions one but means something else;
    # unlisted: a product that is not in the catalog
    kind: Literal["catalog", "trap", "unlisted"]
    expected_product_id: str | None
    split: Literal["development", "held_out"]
    authorship_method: Literal["ai_generated", "manually_authored"]
    human_reviewed: StrictBool

    @model_validator(mode="after")
    def check_expected_product(self) -> "BuyerQuery":
        if (self.kind == "catalog") != (self.expected_product_id is not None):
            raise ValueError("only catalog queries have an expected product")
        return self


def load_queries(path: Path, knowledge_base: KnowledgeBaseService) -> list[BuyerQuery]:
    lines = path.read_text(encoding="utf-8").splitlines()
    queries = [BuyerQuery.model_validate_json(line) for line in lines if line.strip()]
    if len({row.id for row in queries}) != len(queries):
        raise ValueError("Duplicate query ID.")
    if len({row.query.casefold() for row in queries}) != len(queries):
        raise ValueError("Duplicate query.")
    known = {product.product_id for product in knowledge_base.products}
    unknown = {row.expected_product_id for row in queries} - known - {None}
    if unknown:
        raise ValueError(f"Unknown product IDs: {sorted(unknown)}")
    return queries
