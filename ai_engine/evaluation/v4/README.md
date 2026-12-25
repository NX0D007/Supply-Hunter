# Retrieval quality validation v4

Run from the `ai_engine` directory:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v1.create_queue
.\.venv\Scripts\python.exe -m evaluation.v4.evaluate `
  --output evaluation\v4\results\quality_validation_run_001.json
```

The frozen v4 report is `evaluation/v4/results/quality_validation.json`;
new runs require a fresh output path and cannot overwrite historical reports.
It leaves the frozen v2 baseline and v3 comparison report unchanged. Before
writing, it reruns the legacy exact and candidate strategies on the frozen
v2 dataset/catalog, verifies v2 hash/metric parity via the v3 evaluator, then
checks the per-group metrics against the saved v3 report.

The report includes match-strategy counts and score ranges, known/unknown
label disagreements, category and term-ranking metrics, stage traces,
candidate evidence, score components, language adjustments, runner-up margin,
threshold decision, and review priorities. Since no cases have human judgments,
the false-positive section explicitly marks counts as disagreements with
unreviewed seed labels; `verified_false_positive_count` remains null.
The edge tests include a separate synthetic collision probe (`cheat` matching
`wheat` at the inclusive 0.80 fuzzy threshold); it is not part of the benchmark
or a human judgment, and illustrates why thresholds need reviewed hard
negatives before production use.

The separate `evaluation/reviewed_v1` queue preserves current seed labels only
as unverified context. All records start pending. Human reviewers must provide
their own product/abstention, category, and term-level judgments with rationale
and evidence before any results can be described as domain-reviewed. The report
includes a separate human-reviewed evaluation section: it remains
`not_ready` until records have an adjudicated judgment, then reports product
decision accuracy, expected-product coverage, accepted-match precision,
abstention false-accept rate, category accuracy, and term-ranking metrics.
