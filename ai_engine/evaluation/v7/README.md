# Buyer-style queries (evaluation v7)

100 product searches worded the way a buyer might type them, in French, English
and Arabic, including typing mistakes. They are the common test for comparing
the current rules with other methods, such as embeddings.

| Kind | Queries | Correct answer |
|---|---|---|
| `catalog` | 60, three for each of the 20 products | that product |
| `trap` | 20 that contain a catalog word but mean something else, such as `wool detergent` | no match |
| `unlisted` | 20 for products that are not in the catalog | no match |

A finished article made from a catalog material, such as cotton towels, counts
as a trap: the catalog only holds the material.

## Rules for a fair comparison

- Tune prompts, thresholds and catalog terms on `development` (40 queries) only.
- Compare methods on `held_out` (60 queries). Held-out mistakes are not listed
  in the report.
- Do not copy test queries into the catalog.

## Result of the current rules (retrieval v4)

| Split | Overall | Catalog | Traps | Unlisted |
|---|---|---|---|---|
| Development | 17/40 | 5/20 | 2/10 | 10/10 |
| **Held out** | **25/60** | 11/40 | 4/10 | 10/10 |

Always answering "no match" would score 20/60 on the held-out split, so read the
catalog and trap columns, not only the total.

## Embeddings alone do not beat the rules

Measured on 25 December 2026 with `paraphrase-multilingual-MiniLM-L12-v2`:

| Held-out split | Overall | Catalog | Traps | Unlisted |
|---|---|---|---|---|
| Rules | **25/60** | 11/40 | 4/10 | 10/10 |
| Embeddings, or both combined | 20/60 | 0/40 | 10/10 | 10/10 |

The threshold chosen on the development split is 0.99, so embeddings answer
"no match" to everything. No lower threshold gives more correct answers, for two
reasons shown by `evaluation.v7.diagnose` on the development split:

- **Traps look like products.** An olive oil press scores 0.97 for olive oil,
  while the right product for "raw lint for spinning mill" scores 0.50.
- **The ranking is often wrong.** The right product is first for 9 of 20 queries,
  in the first 3 for 15 and in the first 5 for 16.

`evaluation.v7.with_groq` tests the next idea: a language model chooses between
the candidates or answers "none".

## Limits

The queries and labels were generated with an AI tool and have not been reviewed
by a person (`authorship_method: "ai_generated"`, `human_reviewed: false`). The
set is small and does not come from real search logs. The same AI tool also
helped write the methods being compared, so a set written by real buyers would
be a stronger test.

## Run it

```powershell
.\.venv\Scripts\python.exe -m evaluation.v7.evaluate
```

To score another method, pass `evaluate()` a function that takes a query and its
language and returns a product ID or `None`.
