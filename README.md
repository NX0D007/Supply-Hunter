<div align="center">

# 🎯 SupplyHunter

### Find suppliers faster, smarter.

A Chrome extension that turns a few clicks into **sharp Google searches** to find<br>
**manufacturers, wholesalers, distributors & importers** in France 🇫🇷 and Belgium 🇧🇪

<br>

![Chrome](https://img.shields.io/badge/Chrome-Extension-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)
![Manifest V3](https://img.shields.io/badge/Manifest-V3-2563EB?style=for-the-badge)
![JavaScript](https://img.shields.io/badge/Vanilla-JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)
![Markets](https://img.shields.io/badge/Markets-FR%20%7C%20BE-10B981?style=for-the-badge)

[Features](#-features) • [How it works](#-how-it-works) • [Install](#-installation) • [Structure](#-project-structure) • [Roadmap](#-roadmap) • [Contact](#-credits)

</div>

---

## 💡 Why SupplyHunter?

Sourcing on Google means typing the same long queries over and over:
platform, company type, product, region… and hoping you didn't forget a filter.

**SupplyHunter builds the query for you.** Pick what you need, click once, get targeted results.

> _📸 GIF demo coming soon_

---

## ✨ Features

| | Feature | Details |
|---|---|---|
| 🏭 | **Company type** | Fabricant, producteur, grossiste, distributeur, importateur, détaillant, négociant |
| 🔁 | **Product synonyms** | `tournevis, visseuse, embout` → searches all of them at once |
| 🎯 | **Precision** | *Souple* (one company type) or *Large* (all supplier types) |
| 📍 | **Location filters** | Region, department / province, or a specific commune |
| 🏷️ | **Tag selection** | Search & pick several locations, remove them in one click |
| 🌐 | **Platforms** | Business registries + B2B directories, or your own site |
| 📋 | **Copy** | Share the generated search with your team |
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
Produit     : tournevis, visseuse
Type        : Grossiste
Pays        : France  →  Départements : Rhône, Isère
Plateforme  : Societe.com
```

SupplyHunter generates:

```
site:societe.com grossiste (tournevis OR visseuse) ("Rhône" OR "Isère")
```

Then **Open** it in a new tab or **Copy** it to share. ⚡

---

## 🚀 Installation

1. **Download** this repo (`Code` → `Download ZIP`) and unzip it
2. Go to `chrome://extensions` and turn on **Developer mode**
3. Click **Load unpacked** and select the folder
4. Pin **SupplyHunter** to your toolbar, and you're ready 🎯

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
├── popup.html / popup.js    # Popup UI + entry point
├── style.css                # Main styles
├── data/
│   ├── countries/           # One file per country (regions, platforms…)
│   └── keywords/            # Company type keywords
├── modules/
│   ├── LocationSelector/    # Search, dropdown & tags for locations
│   ├── storage/             # Remembers the last search
│   └── theme/               # Dark / light mode
└── utils/
    ├── queryBuilder.js      # Builds the Google query
    └── domUtils.js          # Connects the UI to the logic
```

🌍 **Adding a country** = one new file in `data/countries/`, nothing else to rewrite.

---

## 🧭 Roadmap

- [x] France & Belgium support
- [x] Product synonyms
- [x] Copy button & search memory
- [x] Europages & Kompass
- [ ] Supplier shortlist with **CSV / Excel export**
- [ ] Search several platforms in one click
- [ ] Saved searches
- [ ] Dutch keywords for Flanders 🇧🇪
- [ ] GIF demo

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
