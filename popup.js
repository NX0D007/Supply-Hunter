import { state } from './modules/LocationSelector/index.js';
import { buildQuery } from './utils/queryBuilder.js';
import { setupDomEvents } from './utils/domUtils.js';
import { setupSmartSearch } from './modules/smartSearch/index.js';
import { setupHistory } from './modules/history/index.js';
import { setupFollowUp } from './modules/followUp/index.js';
import { setupTabs } from './modules/tabs/index.js';
import companyKeywords from './data/keywords/companyKeywords.js';
import { setupAiPanel } from './modules/aiAssist/aiPanel.js';

document.addEventListener('DOMContentLoaded', function () {
  setupTabs();

  // Initialisation par défaut si nécessaire
  if (!state.currentCountry) state.currentCountry = 'France'; 
  if (!state.currentLocationType) state.currentLocationType = 'region';
  
  // ✅ CORRECTION : Utilisez .toLowerCase()
  const form = setupDomEvents({ 
    buildQuery, 
    companyKeywords, // fichier complet : le bon pays est choisi au moment de la recherche
    onSearch: (search) => addToHistory(search)
  });
  const addToHistory = setupHistory(form);
  setupSmartSearch(form);
  const { clearStatus } = setupFollowUp(form);
  document.getElementById('generateBtn').addEventListener('click', clearStatus);

  // SupplyHunter AI : bloc "Enrichir" sous le champ Produit
  setupAiPanel({ productInput: document.getElementById('product') });
});
