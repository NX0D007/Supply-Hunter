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
text is preserved; matching is exact after NFC normalization, whitespace
normalization, and case folding. No stemming, translation, fuzzy matching, or
semantic inference is performed. Duplicate product IDs and ambiguous exact
match labels fail dataset loading rather than selecting an arbitrary product.

Only `synonyms` are returned as optimizer suggestions. A translated
`terminology` label may identify a product but is not automatically exposed as
a synonym. All included terms should be reviewed against real supplier-search
results before expanding this dataset or treating it as production sourcing
advice.
