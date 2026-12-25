# Blind human-review campaign v3

This campaign layer creates a coordinator-only batch and versioned, blinded
review packets. Reviewers receive only the packet JSON and the static
`reviewer.html` form. Do not send them the batch, manifest, seed labels,
split map, packet-manifest sidecar, event log, or retrieval diagnostics. The local form makes no
network requests and downloads a JSON submission for coordinator import.

The current campaign intentionally starts with every split set to
`development`. Generate and edit a split map before creating the immutable
campaign. Keep product/query families together when assigning held-out rows;
the current six-product, 100-query pilot is exploratory and does not support
category-wide quality claims.

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.create_split_template `
  --batch evaluation\reviewed_v2\batches\review_batch_002.jsonl `
  --output evaluation\reviewed_v3\batches\pilot-001.split-map.json
```

Edit the JSON values to `development`, `held_out`, or `challenge`, then create
the blind campaign. Every example must have an explicit split before packets
can be exported:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.create_campaign `
  --campaign-id pilot-001 `
  --split-map evaluation\reviewed_v3\batches\pilot-001.split-map.json
```

Export one packet for each independent reviewer. Each packet omits seed labels,
retrieval results, challenge tags, evaluation splits, and original benchmark
IDs. Product-card terminology and source-checked notes are context, not match
predictions. The coordinator manifest maps opaque task IDs back to batch IDs.
Current product cards do not contain complete inclusion/exclusion specifications
for every concept; a domain expert should complete those product-scope notes
before using this pilot to make broad judgments.

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.export_packet `
  --batch evaluation\reviewed_v3\batches\pilot-001\review_batch.jsonl `
  --manifest evaluation\reviewed_v3\batches\pilot-001\review_batch.manifest.json `
  --reviewer-id reviewer-one `
  --output evaluation\reviewed_v3\batches\pilot-001\reviewer-one.packet.json

.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.export_packet `
  --batch evaluation\reviewed_v3\batches\pilot-001\review_batch.jsonl `
  --manifest evaluation\reviewed_v3\batches\pilot-001\review_batch.manifest.json `
  --reviewer-id reviewer-two `
  --output evaluation\reviewed_v3\batches\pilot-001\reviewer-two.packet.json
```

Open `evaluation\reviewed_v3\reviewer.html` in a browser, load the assigned
packet, complete the independent judgments, and download the submission.
Import each submission through the validator; the campaign event log only
changes after the entire submission passes packet/batch hash, reviewer, task,
schema, and state-transition checks:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.import_submission `
  --batch evaluation\reviewed_v3\batches\pilot-001\review_batch.jsonl `
  --manifest evaluation\reviewed_v3\batches\pilot-001\review_batch.manifest.json `
  --packet evaluation\reviewed_v3\batches\pilot-001\reviewer-one.packet.json `
  --submission path\to\reviewer-one.submission.json `
  --events evaluation\reviewed_v3\batches\pilot-001\review_batch.events.jsonl
```

Repeat for reviewer two, using the corresponding packet and submission. The
importer records both the reviewer-supplied review timestamp and coordinator
ingestion timestamp, with campaign and packet identifiers on each event.
Reviewer IDs are pseudonymous and self-entered in the offline workflow; the
coordinator must assign and control the ID-to-person roster. This tool is not
authentication or tamper-proof storage.

After both first-pass judgments, disagreements and any `uncertain` term
judgment are disputed. Export an adjudication packet only after both reviewers
have submitted; it shows their judgments and evidence but still hides seed
labels and retrieval predictions. The adjudicator uses the same offline form:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v3.export_packet `
  --batch evaluation\reviewed_v3\batches\pilot-001\review_batch.jsonl `
  --manifest evaluation\reviewed_v3\batches\pilot-001\review_batch.manifest.json `
  --events evaluation\reviewed_v3\batches\pilot-001\review_batch.events.jsonl `
  --mode adjudication `
  --reviewer-id adjudicator-one `
  --output evaluation\reviewed_v3\batches\pilot-001\adjudicator-one.packet.json
```

Import that downloaded submission using the same `import_submission` command,
with the adjudicator packet and submission paths. The workflow rejects an
adjudicator who participated in either first-pass review and rejects a final
adjudication that leaves term relevance marked uncertain. Seed-label
approve/reject/correct actions are rejected until two independent judgments
exist. For a coordinator seed-label audit, use the existing validated
`evaluation.reviewed_v2.append_event` command with a `label_action` event
bound to the batch version and packet manifest. Keep each event log and
snapshot; never edit a previous revision.

Create a new immutable snapshot and, once held-out examples are fully
adjudicated, a new v5 report:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v2.apply_events `
  --batch evaluation\reviewed_v3\batches\pilot-001\review_batch.jsonl `
  --events evaluation\reviewed_v3\batches\pilot-001\review_batch.events.jsonl `
  --output evaluation\reviewed_v3\batches\pilot-001\review_snapshot_001.jsonl

.\.venv\Scripts\python.exe -m evaluation.v5.evaluate `
  --review-snapshot evaluation\reviewed_v3\batches\pilot-001\review_snapshot_001.jsonl `
  --output evaluation\v5\results\human_validation_pilot_001.json
```

Only complete, adjudicated `held_out` records enter the headline human
evaluation. Pending, partial, disputed, development, and challenge records
remain excluded. Reports use create-only output; choose a fresh path for each
run. The frozen v2/v3/v4 reports and existing v5 report path are protected.

The 100-example batch is suitable for testing reviewer instructions and the
workflow, not for claiming general multilingual retrieval quality. It spans
only six product concepts; the seed relevance labels are sparse and
English-only. Enrich the independently reviewed dataset with real query
variation, French relevance labels, hard negatives, and broader product
coverage before tuning or making category-wide claims.
