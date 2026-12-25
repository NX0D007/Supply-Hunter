# Deterministic retrieval comparison v3

Run from the `ai_engine` directory:

```powershell
.\.venv\Scripts\python.exe -m evaluation.v3.evaluate `
  --output evaluation\v3\results\retrieval_comparison_run_001.json
```

The comparison runs the legacy exact retriever and the new deterministic
multi-stage retriever against the unchanged evaluation JSONL and a frozen
snapshot of the six v2 catalog files in `evaluation/fixtures/v2_catalog_snapshot`.
It verifies the legacy metrics and input hashes against the saved v2 result
before writing a new report. Frozen historical report paths are protected and
all report writes are create-only.

V1/v2 datasets and result files are not changed. The legacy report writers were
made create-only; the frozen v2 metric contract is unchanged: fixed-denominator
Precision@5, Recall@5, and MRR over
the full returned synonym list. The report also includes known-product match
precision, unknown false-accept rate, category accuracy, ambiguous-match
counts, and per-example results.

The retrieval sequence is exact label, contiguous phrase, reordered
multi-token label, then one-edit fuzzy token matching. Fuzzy matching only
considers tokens at least five characters long. Exact matches score 1.0;
phrase and token scores include a coverage component; fuzzy scores are the
mean normalized token similarity. Candidates below 0.80 are rejected, and
near-tied candidates within 0.03 are treated as ambiguous. A supplied language
adds a 0.02 ranking preference. These scores and thresholds are deterministic
heuristics, not calibrated probabilities. The current benchmark is manually
authored and unreviewed, with relevance labels only in English; it is useful
for regression checks but not for setting production thresholds or claiming
multilingual quality.
