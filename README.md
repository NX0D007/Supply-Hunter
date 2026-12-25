<div align="center">

<img src="icons/logo.svg" width="96" alt="SupplyHunter logo">

# SupplyHunter AI

### Describe the supplier you need. Get the right Google search.

A Chrome extension that helps buyers find **manufacturers, wholesalers, distributors and importers**<br>
in France 🇫🇷 and Belgium 🇧🇪, from one sentence in French.

<br>

![Chrome](https://img.shields.io/badge/Chrome-Extension-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)
![Manifest V3](https://img.shields.io/badge/Manifest-V3-2563EB?style=for-the-badge)
![JavaScript](https://img.shields.io/badge/Vanilla-JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)
![Groq](https://img.shields.io/badge/AI-gpt--oss--20b%20on%20Groq-F97316?style=for-the-badge)

[Why it matters](#-why-it-matters) • [What I built](#-what-i-built) • [How the AI works](#-how-the-ai-works) • [Accuracy](#-accuracy) • [Install](#-installation) • [License](#-license) • [Credits](#-credits)

<br>

<img src="supplyhunter-demo-v4.gif" alt="SupplyHunter demo: a sentence fills in the form, then becomes one Google search on several sites" width="860">

<sub>Recorded in the extension with real answers from <code>gpt-oss-20b</code>, saved beforehand and replayed at their real speed.</sub>

</div>

---

## 💡 Why it matters

Finding a supplier sounds simple, until you try it. Companies are spread across registries and B2B directories: Societe.com, Pappers, Kompass, Europages... Each one has its own search, so you repeat the same request again and again.

Google can search all of them at once, but only if you know how to ask:

```
(site:societe.com OR site:pappers.fr) grossiste emballage carton ("Rhône" OR "Isère")
```

Most people never write a search like this. SupplyHunter writes it for them:

- **It saves time.** One search replaces one visit per directory.
- **It finds more options.** Comparing several suppliers is how a buyer negotiates a better price, or finds a replacement when one lets them down.
- **It's open to everyone.** You don't need to know Google's operators or pay for a sourcing tool. A sentence like `je cherche un grossiste en emballages carton dans le Rhône` is enough.
- **You stay in control.** The AI fills in a form that you can read and correct. It never invents a supplier, because the results come from Google.

It's made for buyers, small businesses and anyone who sources products in France or Belgium.

---

## 🚀 What I built

This project started from [Supply-Hunter](https://github.com/NX0D007/Supply-Hunter) by N. Lakhnech, a form that generates Google searches. I turned it into an AI assistant and measured how well it works.

| | What I added | What it changes for the user |
|---|---|---|
| ✨ | **Smart search** | Write one sentence in French, and AI fills in the form |
| 💬 | **Follow-up requests** | Write `plutôt en Bretagne` or `ajoute Lille`, and only that part changes |
| 🎯 | **Accuracy tests** | 68 French requests with their expected answers, to measure the AI instead of guessing |
| 🌐 | **Several sites at once** | One Google search covers every directory you tick, plus your own site |
| 📍 | **City suggestions** | 34,969 French and 565 Belgian cities, suggested as you type |
| ⭐ | **History and favourites** | Find your last 50 searches again, and star the best ones |
| 🎨 | **New design** | A clearer side panel with three tabs, in light and dark mode |

The original form is still there: seven supplier types, *Souple* or *Large* precision, product synonyms (`tournevis, visseuse, embout`), regions and departments, and a link you can copy.

---

## 🧠 How the AI works

```
"grossiste en emballages carton dans le Rhône"
        │
        ▼
   AI (Groq)      understands the sentence and returns structured data
        │
        ▼
   My code        checks it against the real lists of places and sites
        │
        ▼
   The form       you check it, then generate the Google search
```

The main idea is simple: **the AI understands, the code decides.**

- **Structured answers.** The AI must reply in a fixed JSON format, so the extension always knows how to read it.
- **Protection against invented answers.** A city or site that isn't in your sentence is rejected. Regions, departments and known sites come from lists in the code.
- **Small, safe changes.** For a follow-up request, the AI doesn't rewrite the form. It returns a list of changes and the code applies them, so the fields you don't mention keep their value.
- **Clear limits.** If you ask for a country that isn't covered, or don't name a product, SupplyHunter says so instead of guessing.

### 🔒 Your data

| Stays on your computer | Sent to Groq |
|---|---|
| Your history, your favourites and the cities you type in the form | The sentence you write, and the current form for a follow-up request |

Your Groq key is stored on your computer and only used to call Groq. Without a key, the form still works as usual.

---

## 🎯 Accuracy

Each test sentence has a hand-checkable expected form. The sentences run through the real AI, and a request counts only if the product, supplier type, country, places and sites are **all** right.

| Test | All requests | Control requests only | Median answer time |
|---|---|---|---|
| Smart search, first prompt | 20/30 (67%) | none yet | 0.3 s |
| Smart search, current | **40/40 (100%)** | 10/10 | 0.3 s |
| Follow-up requests, first run | **26/28 (93%)** | 8/8 | 0.4 s |

Current scores measured on 25 December 2026 with `openai/gpt-oss-20b` on Groq.

**How to read them:** 30 of the 40 smart search sentences were used to fix the first version, so the 10 control sentences are the fairest measure. These are small test sets, so expect some mistakes on real requests.

**Known mistakes in follow-up requests:**

- `ajoute les palettes en bois` adds "palette" and loses "en bois".
- `plutôt à Lille`, when the form is set to Belgium, keeps Belgium instead of switching to France.

<details>
<summary><b>Run the tests yourself</b></summary>

<br>

1. Save your Groq key in the panel
2. Copy the extension's ID from `chrome://extensions`
3. Open `chrome-extension://<ID>/evals/index.html`
4. Click **Tester la recherche** (about 6 minutes) or **Tester les demandes de suivi** (about 5 minutes)

The sentences are in `evals/cases.js` and `evals/followUpCases.js`. Run the tests again after changing the prompt or the model.

</details>

---

## 📦 Installation

1. **Download** this repo (`Code` → `Download ZIP`) and unzip it
2. Go to `chrome://extensions` and turn on **Developer mode**
3. Click **Load unpacked** and select the folder
4. Click the SupplyHunter icon: the panel opens on the right

To use the AI, create a free key on [console.groq.com/keys](https://console.groq.com/keys) (no credit card), paste it in the **Décrire** tab and click **Enregistrer**.

---

## 🐍 Python service (optional)

`ai_engine/` is a FastAPI service that recognises a product in a small catalogue and suggests equivalent terms in French and English, from the **Termes du catalogue** block of the form. The rest of the extension works without it.

It uses **rules, not a trained model**: exact names, phrases, word order and small typos. The catalogue has 20 products, and its evaluation labels haven't been reviewed independently, so the results in [`ai_engine/evaluation`](ai_engine/evaluation/README.md) don't measure real sourcing quality.

```powershell
cd ai_engine
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Could an AI model do better than the rules?** I compared four methods on 60 searches kept aside from tuning:

| Method | Correct answers |
|---|---|
| Embeddings alone | 20/60 |
| Rules (used by the service today) | 25/60 |
| Embeddings pick 5 products, then `gpt-oss-20b` chooses | 45/60 |
| **`gpt-oss-20b` chooses from all 20 products** | **56/60** |

Always answering "no match" would score 20/60. The best method still accepts 4 of 10 trap searches, which mention a product but ask for something else. The searches were written with an AI tool, not by real buyers. It isn't connected to the service yet: see [the full comparison](ai_engine/evaluation/v7/README.md).

Tests: `.\.venv\Scripts\python.exe -m pytest -q` in `ai_engine`, and `npm run test:extension` in the main folder.

---

## 🌐 Supported sites

| 🇫🇷 France | 🇧🇪 Belgique |
|---|---|
| Societe.com | KBO (Banque-Carrefour des Entreprises) |
| Pappers | Pappers.be |
| PagesJaunes | Companyweb |
| Infogreffe | Infobel |
| Europages | Europages |
| Kompass | Kompass |
| ➕ Custom platform | ➕ Custom platform |

---

## 🧱 Project structure

Plain JavaScript, no framework and no build step. **Data**, **logic** and **interface** live in separate files.

```
SupplyHunter-AI/
├── manifest.json            # Chrome extension config (Manifest V3)
├── background.js            # Opens the side panel on icon click
├── popup.html / popup.js    # Popup UI + entry point
├── style.css                # Main styles
├── fonts/                   # Lexend (SIL Open Font License)
├── icons/                   # Logo (toolbar icons + logo.svg)
├── data/
│   ├── communes/            # French and Belgian cities, for the suggestions
│   ├── countries/           # One file per country (regions, platforms…)
│   └── keywords/            # Company type keywords
├── ai_engine/               # Python service: catalogue, matching rules, evaluation
├── modules/
│   ├── aiAssist/            # "Termes du catalogue" block: terms from the Python service
│   ├── LocationSelector/    # Search, dropdown & tags for locations
│   ├── followUp/            # Follow-up request → AI → changes in the form
│   ├── history/             # Past searches and favourites
│   ├── platforms/           # Site choice
│   ├── smartSearch/         # Sentence → AI → form values
│   ├── storage/             # Remembers the last search and the Groq key
│   ├── tabs/                # Décrire / Formulaire / Historique tabs
│   └── theme/               # Dark / light mode
├── evals/                   # Test sentences that score the AI
└── utils/
    ├── queryBuilder.js      # Builds the Google query
    └── domUtils.js          # Connects the UI to the logic
```

### City data

- **France:** 34,969 communes from [@etalab/decoupage-administratif](https://github.com/datagouv/decoupage-administratif) 6.1.0, INSEE data under the [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence)
- **Belgium:** 565 municipalities from [belgica](https://github.com/pieterjanscheir/belgica) 0.13.0, © Statbel, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only the French and Dutch names were kept.

---

## 📄 License

The code I added is under the [MIT License](LICENSE): you can use, change and share it if you keep the copyright notice.

The original Supply-Hunter code belongs to N. Lakhnech and has no license, so ask its author before reusing it. The font and the city data keep their own licenses.

---

## 🤝 Credits

- **AI features, accuracy tests, new design and search tools:** Nour, [@marnissi-nour](https://github.com/marnissi-nour)
- **Original Supply-Hunter extension:** [N. Lakhnech](https://www.linkedin.com/in/n-lakhnech), [NX0D007/Supply-Hunter](https://github.com/NX0D007/Supply-Hunter)

Suggestions are welcome: fork the project and open a pull request.
