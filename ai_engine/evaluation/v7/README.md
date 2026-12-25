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

## A language model choosing from the whole catalog wins

Measured on 25 December 2026 with `openai/gpt-oss-20b` on Groq. The model picks
one of the candidates or answers "none" (`evaluation.v7.with_groq`).

| Held-out split | Overall | Catalog | Traps | Unlisted |
|---|---|---|---|---|
| Rules | 25/60 | 11/40 | 4/10 | 10/10 |
| Embeddings pick 5, then the model | 45/60 | 25/40 | **10/10** | 10/10 |
| **Model sees all 20 products** | **56/60** | **40/40** | 6/10 | 10/10 |

On the development split, the two methods scored 35/40 and 38/40. Seeing all the
products was chosen from that result, before the held-out run.

- **Choosing 5 products first loses good answers.** On the development split, the
  4 missed products were exactly those that embeddings had left out. A first
  selection only becomes necessary when a catalog is too large for one request.
- **Traps are the weak point.** The model still accepts 4 of 10 articles that only
  mention a product. The catalog score alone would hide this.

Held-out scores come from a single run, with 10 queries per request. The FastAPI
service still uses the rules: this method is tested but not connected to it.

## Limits

The queries and labels were generated with an AI tool and have not been reviewed
by a person (`authorship_method: "ai_generated"`, `human_reviewed: false`). The
set is small and does not come from real search logs. The same AI tool also
helped write the methods being compared, so a set written by real buyers would
be a stronger test.

## Run it

```powershell
.\.venv\Scripts\python.exe -m evaluation.v7.evaluate

# Embeddings and Groq (set GROQ_API_KEY for the last one)
.\.venv\Scripts\python.exe -m pip install -r requirements-embeddings.txt
.\.venv\Scripts\python.exe -m evaluation.v7.compare
.\.venv\Scripts\python.exe -m evaluation.v7.with_groq
```

To score another method, pass `evaluate()` a function that takes a query and its
language and returns a product ID or `None`.
