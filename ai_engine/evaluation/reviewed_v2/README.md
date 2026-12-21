# Versioned multilingual review workflow v2

The v2 workflow leaves `reviewed_v1`, the original benchmark, v2/v3/v4 reports,
and the frozen catalog snapshot unchanged.

Create an editable *new version* of the seed set from the frozen benchmark:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.create_seed_data
```

This writes `data/validation_seed.jsonl` once and refuses to overwrite it.
Additional queries may be added to a separately named seed file using the
same schema, including `language: "ar"` and locale/challenge tags. Do not copy
catalog translations into relevance labels as if they were reviewed; use
`domain_reviewed: false` until reviewers have completed the workflow.

Create a new immutable batch once:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.create_batch
```

By default this creates `batches/review_batch_001.jsonl`, its empty
`review_batch_001.events.jsonl` append-only event log, and a hash manifest.
Creation fails rather than overwriting any existing batch artifact. For a new
round or an expanded multilingual seed set, choose new `--output` and
`--seed-data` paths.

Create the initial immutable, no-review snapshot before collecting judgments:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.apply_events `
  --batch evaluation\reviewed_v2\batches\review_batch_001.jsonl `
  --events evaluation\reviewed_v2\batches\review_batch_001.events.jsonl `
  --output evaluation\reviewed_v2\snapshots\review_snapshot_000.jsonl
```

Append each review event through the validated workflow API
`append_review_event(batch_path, event_log_path, event)`. The event log records
an event ID, pseudonymous actor, timezone-aware timestamp, action, rationale,
and evidence. Supported actions include starting review, approving/rejecting/
correcting seed labels, submitting independent judgments, raising a dispute,
and adjudicating. The source seed labels stay immutable; decisions record
original and corrected values. Use the literal string `"null"` when the
original nullable seed label is absent; use `"<null>"` to explicitly correct a
product/category label to no-match.

For a reviewer event prepared as a JSON file, append it with:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.append_event `
  --batch evaluation\reviewed_v2\batches\review_batch_001.jsonl `
  --events evaluation\reviewed_v2\batches\review_batch_001.events.jsonl `
  --event path\to\review-event.json
```

The command validates the event and the resulting transition against all prior
events before appending. Duplicate IDs, unknown examples, invalid corrections,
out-of-order timestamps, and non-independent adjudications are rejected.

Build a separate immutable snapshot from the batch and event log:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.apply_events `
  --batch evaluation\reviewed_v2\batches\review_batch_001.jsonl `
  --events evaluation\reviewed_v2\batches\review_batch_001.events.jsonl `
  --output evaluation\reviewed_v2\snapshots\review_snapshot_001.jsonl
```

The snapshot command refuses to overwrite an existing revision and emits a
manifest hashing the batch, event log, and derived snapshot. Keep all revisions
and event logs; do not edit prior records to erase reviewer history.

Assign development/held-out/challenge splits with a `split_assigned` event
before review starts. Do not select held-out examples based on model output.
The evaluation runner only uses adjudicated held-out records, and requires
both independent reviewers to explicitly mark product identity, category,
and term relevance as reviewed.

Status transitions distinguish pending, in-review, reviewed, disputed, and
adjudicated. Disagreements in product/abstention, category, or overlapping term
judgments automatically mark a record disputed. Adjudication requires two
independent reviewer judgments and a separate adjudicator.

Only records marked adjudicated and assigned to `held_out` are included in
headline reviewed evaluation. Every held-out reviewer must mark product
identity, category, and term relevance as reviewed. Pending, partial,
disputed, and development records are reported as excluded. Seed labels alone
never qualify a case for reviewed metrics.

The v5 report includes pairwise agreement and Cohen's kappa when defined. Term
agreement is computed only for term/language pairs independently judged by
both reviewers. Small samples and class imbalance can make kappa unstable;
report counts and observed agreement alongside it.
