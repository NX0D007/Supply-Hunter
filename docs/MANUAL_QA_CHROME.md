# SupplyHunter AI — Manual QA in Chrome

Manual checks for the **Termes du catalogue** block in the side panel (under *Produit*).
Every expected result below was **measured** against the backend on 2026-12-21
(API on retrieval v4 — v3 plus hyphen, accent and longest-phrase rules; catalog of 20 products). If the catalog or retrieval rules
change, re-measure before using these expectations.

## Setup (once per session)

1. Start the backend — terminal in `ai_engine`:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
   Expected: `Uvicorn running on http://127.0.0.1:8000`.
2. `chrome://extensions/` → **Developer mode** on → **Load unpacked** →
   select the repository root (the folder that contains `manifest.json`).
   After any code change: click the reload icon on the SupplyHunter card.
3. Click the SupplyHunter icon → side panel opens.
   Badge next to *Termes du catalogue* must read **Connecté** (green).
4. Debugging: right-click inside the panel → **Inspect** →
   *Console* (errors) and *Network* (look for `optimize` and `health`).

**Language selector matters.** *auto* sends no language: synonyms in all
languages are listed and there is no +0.02 language bonus. Choosing
*Français*/*English* applies the bonus when the matched term is in that
language and limits synonyms to that language. Equivalent terms are always
cross-language. Arabic is never displayed.

Legend for *Méthode*: exact = « Correspondance exacte », phrase = « Expression
reconnue dans la saisie », fuzzy = « Correspondance approchée (faute de frappe probable) ».

---

## Test 1 — Exact catalog match

| Input | Langue | Expected |
|---|---|---|
| `carton` | auto | Catégorie **Packaging** · Reconnu via « carton » · exact · terms `paperboard EN`, `cardboard EN` · review notice shown (*needs_native_review*) |
| `carton` | Français | same, but terms only `paperboard EN` · score 1.02 |

Pass if: no duplicate terms, `carton` is not offered back as a term.

## Test 2 — French product

| Input | Langue | Expected |
|---|---|---|
| `pompe centrifuge` | Français | **Industrial equipment** · exact · term `centrifugal pump EN` · review notice shown |
| `blé` | Français | **Food and agriculture** · exact · term `wheat EN` · no review notice |

Most French input yields cross-language equivalents only; the one product
with a French synonym is ethanol (`alcool éthylique`), see Test 13.

## Test 3 — English product

| Input | Langue | Expected |
|---|---|---|
| `baking soda` | English | **Chemicals** · exact · terms `sodium bicarbonate EN`, `bicarbonate de sodium FR`, `bicarbonate of soda EN` |
| `centrifugal pump` | English | **Industrial equipment** · exact · term `pompe centrifuge FR` |

## Test 4 — Alternative wording (phrase inside a longer query)

| Input | Langue | Expected |
|---|---|---|
| `tissu en coton industriel` | Français | **Textiles** · phrase · via « coton » · term `cotton EN` · score 0.9425 |
| `tissu en coton industriel` | auto | same, plus `lint (cotton) EN` · score 0.9225 |
| `Industrial cotton fabric` | English | **Textiles** · phrase · via « cotton » · terms `coton FR`, `lint (cotton) EN` · score 0.95 |

## Test 5 — Typographical errors

| Input | Langue | Expected |
|---|---|---|
| `centrfugal pump` | English | **Industrial equipment** · fuzzy · terms `centrifugal pump EN`, `pompe centrifuge FR` |
| `sodium bicarbonat` | English | **Chemicals** · fuzzy · 4 terms incl. `bicarbonate de sodium FR` |
| `centrifugal pmup` | English | « Produit absent du catalogue » — *known limitation*: swapped letters count as 2 edits; fuzzy allows 1 |

Pass if: fuzzy results say « approchée », and no unrelated product appears.

## Test 6 — Ambiguous input

| Input | Langue | Expected |
|---|---|---|
| `coton carton` | auto | Yellow « Plusieurs produits correspondent… » · candidates `paperboard (Packaging)` and `cotton (Textiles)` · **no checkboxes** · Détails: both score 0.945 |

## Test 7 — Unknown product

| Input | Langue | Expected |
|---|---|---|
| `chaussures de sport` | Français | « Produit absent du catalogue SupplyHunter AI : aucun terme n'est proposé. » · no terms, no Détails |
| `laptop` | auto | same |
| `bicarbonate de soude` | Français | same — *deliberate omission*: the catalog's review notes cite an OQLF caution that it can be confused with sodium hydroxide |

## Test 8 — Empty input

Clear *Produit* (or type only spaces / `, ,`) → click **Suggérer des termes**.
Expected: « Écrivez d'abord un produit à analyser. », focus returns to *Produit*,
and **no `optimize` request** appears in the Network tab.

## Test 9 — Backend unavailable

Stop uvicorn (Ctrl+C) → click **Suggérer des termes** with `carton`.
Expected: red « Serveur SupplyHunter AI injoignable. Est-il démarré ? », badge
**Hors ligne**, the rest of the form still works (Générer la recherche).
Restart uvicorn → click **Suggérer des termes** again → badge returns to **Connecté**.

Optional: *Connexion au serveur* → enter `http://127.0.0.1:9999` → Enregistrer →
badge **Hors ligne**. Put back `http://127.0.0.1:8000` → **Connecté**.
Invalid address (`abc`) → « Adresse invalide… ».

## Test 10 — Case, accents, whitespace, punctuation

| Input | Langue | Expected |
|---|---|---|
| `  CARTON  ` | auto | identical to Test 1 (auto) |
| `BLÉ` | auto | **Food and agriculture** · exact · `wheat EN` |
| `circuit imprime` (no accent) | Français | **Electronics** · fuzzy · terms `circuit imprimé FR`, `printed circuit board EN` |
| `Pompe-Centrifuge!` | Français | **Industrial equipment** · phrase · Saisie « Tirets ignorés » (v4) |
| `ble` (no accent) | Français | **Food and agriculture** · exact · via « blé » · Saisie « Accents ignorés » (v4) |
| `pump` | auto | « absent du catalogue » (no single-word label) |

Remaining known limitations (pinned by tests): swapped letters
(`centrifugal pmup`) and `canne à sucre` → sugar.

## Test 11 — End to end: terms into the Google search

1. *Produit*: `carton` · Langue auto → **Suggérer des termes** → keep both boxes ticked →
   **Ajouter les termes cochés**.
   Expected: *Produit* becomes `carton, paperboard, cardboard`; button reads « Termes ajoutés ✓ ».
2. Click **Suggérer des termes** again: still analyses `carton` (first term only).
3. Click **Générer la recherche**.
   Expected: the query contains `(carton OR paperboard OR cardboard)`.
4. Close and reopen the side panel: *Produit* still contains the three terms (form memory).

## Test 12 — Dark mode

Toggle 🌙/☀️: the AI block, badges and checkboxes stay readable.

---

## Test 13 — Catalog expansion (AGROVOC, 2026-12-21)

| Input | Langue | Expected |
|---|---|---|
| `huile d'olive` | Français | **Food and agriculture** · exact · term `olive oil EN` |
| `Huile d’olive vierge` | Français | same product · phrase · terms `huile d'olive FR`, `olive oil EN` |
| `dattes` | Français | **Food and agriculture** · fuzzy (plural) · terms `datte FR`, `dates EN` |
| `palettes` | Français | **Packaging** · fuzzy (plural) · terms `palette FR`, `pallets EN` · review notice shown |
| `alcool éthylique` | Français | **Chemicals** · exact · terms `éthanol FR`, `ethanol EN` |
| `wool yarn manufacturer` | English | **Textiles** · phrase · term `laine FR` |
| `fleece` | English | « absent du catalogue » (deliberately not mapped to wool) |
| `sel` | Français | « absent du catalogue » (salt is not mapped to sodium chloride) |
| `organic wheat flour` | English | **Food and agriculture** · wheat flour · Saisie « Expression la plus longue retenue » (v4) |
| `canne à sucre` | Français | **Known quirk**: matches sugar (sugar cane is a crop) |
| `toile de lin` | Français | **Known quirk**: matches flax (linen fabric) · review notice shown |

## Recording results

For each test note: date, pass/fail, and for any failure the panel text plus
the first red Console line. Do not edit the expectations to match a failure —
open an issue instead.
