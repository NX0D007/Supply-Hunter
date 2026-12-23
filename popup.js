import { state } from './modules/LocationSelector/index.js';
import { buildQuery } from './utils/queryBuilder.js';
import { setupDomEvents } from './utils/domUtils.js';
import { setupSmartSearch } from './modules/smartSearch/index.js';
import companyKeywords from './data/keywords/companyKeywords.js';

document.addEventListener('DOMContentLoaded', function () {
  // Initialisation par défaut si nécessaire
  if (!state.currentCountry) state.currentCountry = 'France'; 
  if (!state.currentLocationType) state.currentLocationType = 'region';
  
  // ✅ CORRECTION : Utilisez .toLowerCase()
  const form = setupDomEvents({ 
    buildQuery, 
    companyKeywords, // fichier complet : le bon pays est choisi au moment de la recherche
    state 
  });
  setupSmartSearch(form);
});
