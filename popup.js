import { state } from './modules/LocationSelector/index.js';
import { buildQuery } from './utils/queryBuilder.js';
import { setupDomEvents } from './utils/domUtils.js';
import companyKeywords from './data/keywords/companyKeywords.js';
import { setupAiPanel } from './modules/aiAssist/aiPanel.js';

document.addEventListener('DOMContentLoaded', function () {
  // Initialisation par défaut si nécessaire
  if (!state.currentCountry) state.currentCountry = 'France'; 
  if (!state.currentLocationType) state.currentLocationType = 'region';
  
  // ✅ CORRECTION : Utilisez .toLowerCase()
  setupDomEvents({ 
    buildQuery, 
    companyKeywords, // fichier complet : le bon pays est choisi au moment de la recherche
    state 
  });

  // SupplyHunter AI : bloc "Enrichir" sous le champ Produit
  setupAiPanel({ productInput: document.getElementById('product') });
});
