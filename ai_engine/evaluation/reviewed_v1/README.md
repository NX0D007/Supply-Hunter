# Human review queue v1

The JSONL queue at `data/review_queue.jsonl` is derived from the unchanged v2
benchmark. It is an annotation work queue, **not a reviewed dataset**:
every record starts with `review_status: "pending"`, and `seed_labels` retain
the previous unreviewed labels only as context. Do not treat those seed labels
as reviewer decisions.

Regenerate the queue from the frozen source benchmark and catalog with:

```powershell
.\.venv\Scripts\python.exe -m evaluation.reviewed_v1.create_queue
```

Each record separates seed labels from reviewer judgments. A judgment records
a pseudonymous reviewer ID, reviewed languages, domain expertise, product or
abstention decision, category, term-level relevance, rationale, and evidence
references. Keep independent judgments; records marked `adjudicated` require
at least two reviewer judgments and a separate adjudicated judgment. Use
`challenge_tags` for cases such as plural, typo, word order, modifiers,
near-neighbor, out-of-catalog, and ambiguity. Assign development/held-out
splits by product concept, not by near-duplicate query wording.

Only mark a judgment reviewed when a qualified human has checked it. Arabic
records require a reviewer qualified in Arabic and the relevant product domain.
The current queue has no human judgments and must not be used to claim domain
validation.
