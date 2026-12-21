# Human-reviewed retrieval evaluation v5

The v5 report compares legacy exact retrieval with the deterministic candidate
retriever, while calculating headline validation metrics only from complete,
adjudicated, held-out human-review records. It checks hashes and aggregate
parity with frozen v2 and v3 and records the v4 report hash. The default pending
batch produces `reviewed_evaluation.status: "not_ready"` and null reviewed
metrics; its unreviewed seed-label comparison is kept in a separate,
explicitly-labeled section.

Report writes are create-only, and the historical `human_validation.json`
path plus all v2/v3/v4 report paths are protected. Select a fresh output path
for every new evaluation.

Generate a distinct report from an applied review snapshot:

```powershell
.\.venv\Scripts\python.exe -m evaluation.v5.evaluate `
  --review-snapshot evaluation\reviewed_v2\snapshots\review_snapshot_001.jsonl `
  --output evaluation\v5\results\human_validation_001.json
```

The report includes review-state exclusions, language-specific metrics,
inter-reviewer observed agreement, Cohen's kappa when exactly two reviewers
are present and kappa is defined, and reviewer-pair agreement. Term agreement
uses only terms independently judged by both reviewers. Kappa is descriptive
and can be unstable for small or highly imbalanced samples.

The review snapshot may contain additional reviewed examples, including
Arabic, beyond the frozen English/French benchmark. All frozen benchmark IDs
must remain present with their original seed labels, while additional cases
are evaluated from their adjudicated judgments. The frozen v2/v3 comparison
continues to use only the original benchmark rows.

Per-example retrieval diagnostics include candidates from every strategy,
not only the first strategy with a match. Each candidate includes label
language/source, match type, score components, token/edit alignment, and a
filter reason. This improves investigation of stage preemption and missed
matches; scores remain deterministic heuristics, not calibrated probabilities.
