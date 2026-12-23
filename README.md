<div align="center"> 

<img src="icons/logo.svg" width="96" alt="SupplyHunter logo">

# SupplyHunter

### Find suppliers faster, smarter.

A Chrome extension that turns a few clicks into **sharp Google searches** to find<br>
**manufacturers, wholesalers, distributors & importers** in France 🇫🇷 and Belgium 🇧🇪

<br>

![Chrome](https://img.shields.io/badge/Chrome-Extension-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)
![Manifest V3](https://img.shields.io/badge/Manifest-V3-2563EB?style=for-the-badge)
![JavaScript](https://img.shields.io/badge/Vanilla-JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)
![Markets](https://img.shields.io/badge/Markets-FR%20%7C%20BE-10B981?style=for-the-badge)

[Features](#-features) • [How it works](#-how-it-works) • [Install](#-installation) • [Structure](#-project-structure) • [Contact](#-credits)

</div>

---

## 📸 Preview

<p align="center">
  <img src="supplyhunter-demo-v3.gif" alt="SupplyHunter demo" width="380">
</p>

---

## ✨ Features

| | Feature | Details |
|---|---|---|
| 🧭 | **Side panel** | Opens on the right of Chrome and stays open while you browse |
| ✨ | **Smart search** | Describe what you need in French, AI fills in the form |
| 💬 | **Follow-up requests** | Write `plutôt en Bretagne` or `ajoute Lille`, AI changes only that part |
| 🗂️ | **Three tabs** | *Décrire* (write a sentence), *Formulaire* (fill it in yourself) or *Historique* |
| 🙋 | **Easy to use** | 3 simple steps, short hints and clear error messages |
| 🏭 | **Company type** | Fabricant, producteur, grossiste, distributeur, importateur, détaillant, négociant |
| 🔁 | **Product synonyms** | `tournevis, visseuse, embout` → searches all of them at once |
| 🎯 | **Precision** | *Souple* (one company type) or *Large* (all supplier types) |
| 📍 | **Location filters** | Region, department / province, or city, with suggestions as you type |
| 🏷️ | **Tag selection** | Search & pick several locations, remove them in one click |
| 🌐 | **Several sites at once** | Business registries, B2B directories and your own site in one Google search |
| 📋 | **Copy** | Edit the search if needed, then open it or copy the link |
| ⭐ | **History** | Find your last 50 searches again, and star the ones you want to keep |
| 💾 | **Memory** | Reopen the popup, your last search is still there (+ reset) |
| 🌙 | **Dark / Light** | Follows your system theme, with a manual toggle |

### 🌐 Supported platforms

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

## 🔧 How it works

You fill in the form:

```
1. Que cherchez-vous ?  emballage, carton  ·  Grossiste
2. Où ?                 France  →  Rhône, Isère
3. Sur quels sites ?    Societe.com, Pappers
```

SupplyHunter generates:

```
(site:societe.com OR site:pappers.fr) grossiste (emballage OR carton) ("Rhône" OR "Isère")
```

Then **Open** it in a new tab or **Copy** it to share. ⚡

---

### ✨ Smart search

In the **Décrire** tab, write a sentence such as `je cherche un grossiste en emballages carton dans le Rhône`, check the filled form, then generate the search.

It uses [Groq](https://console.groq.com)'s free plan, so you need your own key (no credit card):
1. Create a key on [console.groq.com/keys](https://console.groq.com/keys)
2. Paste it in the **Décrire** tab and click **Enregistrer** (the key button at the top lets you change it later)

The key is stored on your computer only. The sentence you write is sent to Groq to be analysed. If you reach the free limit, the form still works as usual.

#### Follow-up requests

After a search, write what you want to change under the result: `ajoute Lille`, `pas sur Pappers`, `je préfère des fabricants`.

The AI never rewrites the form. It only returns a list of changes, and the code applies them, so the fields you don't mention keep their value. Your request and the current form are sent to Groq; your history stays on your computer.

#### Accuracy

| Version | Requests fully correct | Median answer time |
|---|---|---|
| First prompt | 20/30 (67%) | 0.3 s |
| Current | **40/40 (100%)**, including 10/10 control sentences | 0.4 s |

Measured on 23 December 2026 with `openai/gpt-oss-20b` on Groq. A request counts only if the product, supplier type, country, places and site are all right. This is a small test set, so expect some mistakes on real requests.

This score is for the smart search. The follow-up requests have their own test, not measured yet.

`evals/cases.js` holds 40 French sentences with the form each one should produce: simple requests, Belgian places, typos, and requests to refuse. To score the AI on them:
1. Save your Groq key in the panel
2. Copy the extension's ID from `chrome://extensions`
3. Open `chrome-extension://<ID>/evals/index.html` and click **Tester la recherche** (about 6 minutes)

`evals/followUpCases.js` does the same for 28 follow-up requests: click **Tester les demandes de suivi** (about 5 minutes).

Ten of the smart search sentences and eight of the follow-up requests are control sentences, never used to tune the AI. Run the test again after changing the prompt or the model to see if the results improve.

---

## 🚀 Installation

1. **Download** this repo (`Code` → `Download ZIP`) and unzip it
2. Go to `chrome://extensions` and turn on **Developer mode**
3. Click **Load unpacked** and select the folder
4. Pin **SupplyHunter** to your toolbar (puzzle icon → 📌)
5. Click the SupplyHunter icon: the panel opens on the right 🎯

---

## 👥 Who is it for?

✅ **Made for**
- Sourcing specialists & buyers
- Business developers in **B2B supplier search**
- Teams validating wholesalers, manufacturers and distributors
- Anyone targeting the **French & Belgian** markets

❌ **Not made for**
- End customers or service providers
- Small boutiques, franchises or custom craft shops
- Non-supplier companies (legal, consulting, agencies…)

---

## 🧱 Project structure

Modular by design: **data**, **logic** and **UI** live in separate files.

```
Supply-Hunter/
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
├── modules/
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

---

## 🗺️ City data

The city lists are included in the extension, so what you type in the city field is not sent anywhere.

- **France:** 34,969 communes from [@etalab/decoupage-administratif](https://github.com/datagouv/decoupage-administratif) 6.1.0, INSEE data under the [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence)
- **Belgium:** 565 municipalities from [belgica](https://github.com/pieterjanscheir/belgica) 0.13.0, © Statbel, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only the French and Dutch names were kept.

---

## 🤝 Credits

<div align="center">

Designed & developed by **[N. Lakhnech](https://www.linkedin.com/in/n-lakhnech)**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-N.%20Lakhnech-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/n-lakhnech)

`N.A.L` · SupplyHunter Creator

<br>

💬 Suggestions and feature requests are welcome:<br>
feel free to **fork** the project or reach out on **LinkedIn**.

</div>
