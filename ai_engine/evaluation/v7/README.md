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

## Limits

The queries and labels were generated with an AI tool and have not been reviewed
by a person (`authorship_method: "ai_generated"`, `human_reviewed: false`). The
set is small and does not come from real search logs.

## Run it

```powershell
.\.venv\Scripts\python.exe -m evaluation.v7.evaluate
```

To score another method, pass `evaluate()` a function that takes a query and its
language and returns a product ID or `None`.
