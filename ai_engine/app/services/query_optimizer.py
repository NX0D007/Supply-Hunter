import re

from ..schemas import OptimizeResponse


_PRODUCT_TERM_PATTERN = re.compile(r"[^\W_]+(?:[’'-][^\W_]+)*", re.UNICODE)


def optimize_product_name(
    product_name: str,
    language: str | None = None,
) -> OptimizeResponse:
    """Normalize a product name and return its distinct literal word terms."""
    normalized_product = re.sub(r"\s+", " ", product_name).strip()
    terms: list[str] = []
    seen_terms: set[str] = set()

    for match in _PRODUCT_TERM_PATTERN.finditer(normalized_product):
        term = match.group()
        normalized_term = term.casefold()
        if normalized_term not in seen_terms:
            terms.append(term)
            seen_terms.add(normalized_term)

    return OptimizeResponse(
        normalized_product=normalized_product,
        extracted_terms=terms,
        language=language,
        method="deterministic_baseline",
    )
