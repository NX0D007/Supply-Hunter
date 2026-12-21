# Retrieval evaluation

Run from the `ai_engine` directory:

```powershell
.\.venv\Scripts\python.exe -m evaluation.evaluate `
  --output evaluation\results\baseline_run_001.json
```

The script loads `data/sourcing_examples.jsonl`, validates each record against
the current product knowledge base, evaluates the existing exact-match and
curated-synonym services. Its historical default report is
`results/baseline_results.json`. Historical report paths are protected and
all report writes are create-only; choose a new `--output` path for each run.
Override the dataset with `--dataset`. No network access or model dependencies
are used.

## Dataset

The JSON Lines dataset contains 100 manually authored examples: 50 English and
50 French. It covers the six seed categories plus out-of-taxonomy examples.
Each row contains an ID, product description, language, expected category,
optional expected seed-product ID, expected relevant terms, optional known
irrelevant terms, authorship method, review state, and reviewer.

All current examples have `authorship_method: "manually_authored"`,
`domain_reviewed: false`, and no reviewer. These are engineering test labels,
not expert-validated relevance judgments. A null expected product ID means the
product is not represented by the seed knowledge base; the expected category
may still identify its broad category.

## Metrics

Term metrics use only examples with at least one expected relevant term. The
number excluded because the expected-term list is empty is reported for every
group; when no examples are eligible, the three term metrics are `null`.

- **Precision@5:** unique relevant predictions among the first five, divided
  by the number of unique predictions returned in those first five. It is zero
  when nothing is returned.
- **Recall@5:** unique relevant predictions among the first five divided by
  the number of unique expected relevant terms.
- **MRR:** mean reciprocal rank of the first relevant prediction, with zero
  for an eligible example with no relevant prediction.
- **Product matching coverage:** examples with an expected seed-product ID
  matched to that exact ID, divided by all examples with an expected seed ID.
- **Unknown-product handling:** examples with no expected seed-product ID for
  which retrieval returns no product, divided by all examples with no expected
  seed-product ID.

Predictions and expected terms are deduplicated case-insensitively after
Unicode NFC normalization and whitespace normalization. Aggregate term metrics
are macro-averaged per eligible example. Results also include per-language and
per-category breakdowns, correct/incorrect product-match counts, and up to
five successful and failed term-retrieval examples.

This benchmark is intended to exercise the evaluation pipeline and expose
exact-match limitations. It is not representative evidence of supplier-search
quality and should not be used to claim domain validation.
