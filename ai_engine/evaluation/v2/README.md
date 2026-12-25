# Retrieval evaluation contract v2

Run from the `ai_engine` directory:

```powershell
.\.venv\Scripts\python.exe -m evaluation.v2.evaluate `
  --output evaluation\v2\results\baseline_run_001.json
```

This version reads the same explicitly unreviewed benchmark and invokes the
same deterministic retrieval service as v1. It writes results to
`evaluation/v2/results/baseline_results.json`; v1 metrics and result data remain
unchanged. Retrieval and metric logic is unchanged. Frozen historical report
paths cannot be reused as outputs, and report writes are create-only. Use a
new `--output` for each run.
`--dataset` and `--k` can override their defaults.

## Metric contract

- **Precision@k:** relevant unique terms among the first `k` divided by `k`.
  Missing output positions count as non-relevant; an empty prediction list
  scores zero for an eligible example.
- **Recall@k:** relevant unique terms in the first `k` divided by the number
  of unique expected relevant terms.
- **MRR:** mean reciprocal rank of the first relevant prediction across the
  full returned ranking (not truncated at `k`).
- Examples with no expected relevant terms are excluded from all three term
  metrics and counted explicitly. Empty groups produce `null` metric values.
- Metrics are macro-averaged per eligible example. Predictions and expected
  terms are deduplicated after Unicode NFC, whitespace normalization, and
  case folding.
- Product-match coverage and unknown-product handling retain the v1
  denominators and definitions.

Metric keys include the selected cutoff (for example `precision_at_5`), so
reports generated with a different `--k` cannot be mislabelled. Reports include
SHA-256 fingerprints of the dataset and knowledge-base files plus the Python
version. The labels remain manually authored and unreviewed; v2 does not
validate sourcing relevance or add a retrieval strategy.
