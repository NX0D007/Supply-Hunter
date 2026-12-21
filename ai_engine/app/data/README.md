# Multilingual sourcing knowledge base

The JSON files in this directory use schema version 1. Each file describes one
product category and contains products with:

- `product_id`: stable, unique kebab-case identifier.
- `canonical_name`: English canonical label; it must also occur in `terminology.en`.
- `category`: the category name from the containing file.
- `terminology`: canonical labels for the same product concept, keyed by `fr`,
  `en`, and `ar`. These labels identify the same concept in the source
  vocabulary but are not returned as synonyms.
- `synonyms`: separately curated equivalent labels, keyed by language. Empty
  arrays mean that no synonym is currently included for that language.
- `industry_terms`: optional language-keyed terms; empty arrays are allowed.
- `source_references`: source name, URL, and the fields supported by that source.
- `verification_status` and `review_notes`: disclose translation or domain-review
  gaps instead of implying that every entry is fully validated for procurement.

Terms are stored as NFC Unicode and whitespace-normalized at load time. Arabic
text and combining marks are preserved. The deterministic retriever checks
exact labels first, then contiguous phrases, reordered multi-token labels, and
finally a conservative one-edit fuzzy match for tokens of at least five
characters. Fuzzy scores are heuristics, not probabilities; close competing
products are rejected as ambiguous. No stemming, transliteration, automatic
translation, or semantic inference is performed. Duplicate product IDs and
ambiguous exact match labels fail dataset loading rather than selecting an
arbitrary product.

Only curated `synonyms` are returned as optimizer `suggestions`. Translated
`terminology` labels are never returned as synonyms; they are exposed only in
the separate `equivalent_terms` field, and only when a client sends
`include_retrieval: true` to `POST /api/v1/optimize` and the product is
accepted (not ambiguous, not below threshold). Fuzzy matches never generate
new terms: they only identify an existing catalog product. All included terms
should be reviewed against real supplier-search results before expanding this
dataset or treating it as production sourcing advice.
