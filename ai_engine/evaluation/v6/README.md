# Evaluation v6 — retrieval v4 vs v3

`app/services/retrieval_v4.py` wraps the frozen v3 retriever and only acts where
v3 reached no decision (hyphen split, accent folding) or rejected a query as
ambiguous although the competing matches are contained in the longest match.
The API serves v4; evaluators v2–v5 keep using v3, so their reports stay
reproducible.

Run from `ai_engine`:

```powershell
.\.venv\Scripts\python.exe -m evaluation.v6.compare
```

Result (`results/retrieval_v4_comparison.json`, 2026-12-21):

- 100-example benchmark: **0 changed decisions** against both the frozen v2
  catalog snapshot (99/100 expected products for v3 and v4) and the live
  20-product catalog (94/100 for both; the drop comes from five "unknown"
  labels that now name catalog products, not from v4).
- Probe set from Chrome QA: hyphenated and unaccented inputs and
  `organic wheat flour` now resolve; `coton carton` stays ambiguous;
  `centrifugal pmup` (transposition) and `canne à sucre` (false positive)
  are unchanged known limitations.

The benchmark does not contain the failures v4 fixes, so it cannot show a
gain; and its labels are not human-reviewed, so neither result measures
real-world sourcing quality.
