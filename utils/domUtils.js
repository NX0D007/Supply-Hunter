import { loadForm, saveForm, clearForm } from '../modules/storage/formMemory.js';
import { CUSTOM, renderPlatforms, getPlatforms, setPlatforms } from '../modules/platforms/index.js';
import {
  populateCountries,
  populateLocationTypes,
  cleanDepartmentName,
  renderCheckboxes,
  updateTags,
  initSearch,
  initCommuneSearch,
  state
} from '../modules/LocationSelector/index.js';

// Fonction pour gérer l'affichage du champ personnalisé
function handlePlatformChange(platformGroup, customPlatformInput) {
  if (getPlatforms(platformGroup).includes(CUSTOM)) {
    customPlatformInput.style.display = 'block';
  } else {
    customPlatformInput.style.display = 'none';
    customPlatformInput.value = '';
  }
}

// Fonctions pour gérer l'affichage des sections de localisation
function hideAllLocationSections() {
  document.getElementById('regionContainer').style.display = 'none';
  document.getElementById('departmentContainer').style.display = 'none';
  document.getElementById('communeContainer').style.display = 'none';
}

// onSearch est appelé après chaque recherche générée : { query, form }
export function setupDomEvents({ buildQuery, companyKeywords, onSearch }) {
  const countrySelect = document.getElementById('country');
  const locationTypeSelect = document.getElementById('locationType');
  const regionContainer = document.getElementById('regionContainer');
  const departmentContainer = document.getElementById('departmentContainer');
  const communeContainer = document.getElementById('communeContainer');
  const communeInput = document.getElementById('communeInput');
  const regionSearch = document.getElementById('regionSearch');
  const departmentLabel = document.getElementById('departmentLabel');
  const departmentSearch = document.getElementById('departmentSearch');
  const regionCheckboxes = document.getElementById('regionCheckboxes');
  const departmentCheckboxes = document.getElementById('departmentCheckboxes');
  const generateBtn = document.getElementById('generateBtn');
  const openSearchBtn = document.getElementById('openSearchBtn');
  const searchUrlContainer = document.getElementById('searchUrlContainer');
  const searchUrlTextarea = document.getElementById('searchUrl');
  const platformGroup = document.getElementById('platforms');
  const customPlatformInput = document.getElementById('customPlatform');
  const productInput = document.getElementById('product');
  const companyTypeSelect = document.getElementById('companyType');
  const precisionSelect = document.getElementById('precision');
  const copySearchBtn = document.getElementById('copySearchBtn');
  const resetBtn = document.getElementById('resetBtn');
  const popupContainer = document.getElementById('supplyhunter-popup');
  const formError = document.getElementById('formError');

  // Lien Google à partir de la recherche affichée (elle peut être modifiée à la main)
  const toGoogleUrl = (query) => `https://www.google.com/search?q=${encodeURIComponent(query)}`;

  // ERREURS : message clair sous le formulaire au lieu d'une alerte
  const showError = (message, field) => {
    formError.textContent = message;
    formError.style.display = 'block';
    // Le message s'affiche juste sous le champ concerné (sinon au-dessus du bouton)
    if (field) {
      field.insertAdjacentElement('afterend', formError);
      field.classList.add('input-error');
      field.focus();
      formError.scrollIntoView({ block: 'nearest' });
    } else {
      generateBtn.insertAdjacentElement('beforebegin', formError);
    }
  };

  const hideError = () => {
    formError.style.display = 'none';
    productInput.classList.remove('input-error');
    customPlatformInput.classList.remove('input-error');
  };

  // tags container pour région
  const regionTagsContainer = document.createElement('div');
  regionTagsContainer.className = 'tags-container';
  regionSearch.parentNode.insertBefore(regionTagsContainer, regionSearch.nextSibling);

  // tags container pour département/province
  const departmentTagsContainer = document.createElement('div');
  departmentTagsContainer.className = 'tags-container';
  departmentSearch.parentNode.insertBefore(departmentTagsContainer, departmentSearch.nextSibling);

  // tags container pour ville / commune
  const communeTagsContainer = document.createElement('div');
  communeTagsContainer.className = 'tags-container';
  communeInput.parentNode.insertBefore(communeTagsContainer, communeInput.nextSibling);
  const updateCommuneTags = () => updateTags(communeTagsContainer, state.selectedLocations, () => {}, communeInput);

  // ✅ INITIALISER LES PLATEFORMES AU CHARGEMENT
  setTimeout(() => {
    renderPlatforms(platformGroup, state.currentCountry);
    handlePlatformChange(platformGroup, customPlatformInput);
  }, 0);

  // ✅ Gérer le changement de type de localisation
  locationTypeSelect.addEventListener('change', function() {
    state.currentLocationType = this.value;
    hideAllLocationSections();
    state.selectedLocations.clear();
    
    if (this.value === 'region') {
      regionContainer.style.display = 'block';
      updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch);
    } else if (this.value === 'department' || this.value === 'province') {
      departmentContainer.style.display = 'block';
      // ✅ CHANGE LE TITRE ET LE PLACEHOLDER SELON LE TYPE
      departmentLabel.textContent = this.value === 'department' ? 'Départements' : 'Provinces';
      departmentSearch.placeholder = this.value === 'department' ? 
        'Rechercher un département...' : 'Rechercher une province...';
      updateTags(departmentTagsContainer, state.selectedLocations, renderCheckboxes, departmentSearch);
    } else if (this.value === 'commune') {
      communeContainer.style.display = 'block';
      communeInput.value = '';
      updateCommuneTags();
    }
  });

  // Gérer le changement de plateforme
  platformGroup.addEventListener('change', function() {
    handlePlatformChange(platformGroup, customPlatformInput);
  });

  // Init search logic pour région
  initSearch(regionSearch, regionCheckboxes, state.selectedLocations, () => updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch));

  // Init search logic pour département/province
  initSearch(departmentSearch, departmentCheckboxes, state.selectedLocations, () => updateTags(departmentTagsContainer, state.selectedLocations, renderCheckboxes, departmentSearch));

  // Villes : propositions pendant la saisie
  const { addTypedCommune } = initCommuneSearch(communeInput, document.getElementById('communeList'), updateCommuneTags);

  // ✅ Country change - ADAPTER L'INTERFACE
  countrySelect.addEventListener('change', function () {
    state.currentCountry = this.value;
    state.selectedLocations.clear();
    
    // ✅ RESET ET METTRE À JOUR
    hideAllLocationSections();
    locationTypeSelect.value = '';
    
    renderPlatforms(platformGroup, state.currentCountry);
    handlePlatformChange(platformGroup, customPlatformInput);
    
    // ✅ METTRE À JOUR LES TYPES DE LOCALISATION
    populateLocationTypes(locationTypeSelect, 
      () => updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch),
      (s) => renderCheckboxes(regionCheckboxes, s, state.selectedLocations, 
        () => updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch), 
        regionSearch)
    );
  });

  // Generate & open search
  const generate = async () => {
    // Une ville tapée mais pas choisie dans la liste compte aussi
    if (state.currentLocationType === 'commune') await addTypedCommune();

    const product = productInput.value.trim();
    const companyType = companyTypeSelect.value;
    const platforms = getPlatforms(platformGroup);
    const customPlatform = customPlatformInput.value.trim();
    const precision = precisionSelect.value;
    const country = countrySelect.value;

    // VÉRIFICATIONS : on guide l'utilisateur au lieu de bloquer
    hideError();
    if (!product) {
      showError("Écrivez d'abord un produit (ex : emballage).", productInput);
      return;
    }
    if (platforms.length === 0) {
      showError("Choisissez au moins un site.", platformGroup);
      return;
    }
    if (platforms.includes(CUSTOM) && !customPlatform) {
      showError("Entrez le site où chercher (ex : alibaba.com).", customPlatformInput);
      return;
    }

    let finalQuery;
    try {
      finalQuery = buildQuery({
        product,
        companyType,
        platforms,
        customPlatform,
        precision,
        country,
        selectedLocations: state.selectedLocations,
        currentLocationType: state.currentLocationType,
        companyKeywords: companyKeywords[country.toLowerCase()] || {},
        cleanDepartmentName
      });
    } catch (e) {
      showError(e.message);
      return;
    }
    // On affiche la recherche lisible (le lien Google est créé à l'ouverture / la copie)
    searchUrlTextarea.value = finalQuery;
    searchUrlContainer.style.display = 'block';
    searchUrlContainer.scrollIntoView({ behavior: 'smooth' });
    onSearch({ query: finalQuery, form: getFormSnapshot() });
  };
  generateBtn.addEventListener('click', generate);

  openSearchBtn.addEventListener('click', function () {
    const query = searchUrlTextarea.value.trim();
    const url = query ? toGoogleUrl(query) : '';
    if (url && window.chrome && window.chrome.tabs) window.chrome.tabs.create({ url });
  });

  // ===== MÉMOIRE DU FORMULAIRE =====

  // Pendant la restauration, on ne sauvegarde pas (sinon on écrase la mémoire à moitié remplie)
  let isRestoring = false;

  // Photo de l'état actuel du formulaire
  const getFormSnapshot = () => ({
    product: productInput.value,
    companyType: companyTypeSelect.value,
    precision: precisionSelect.value,
    country: countrySelect.value,
    locationType: locationTypeSelect.value,
    selectedLocations: Array.from(state.selectedLocations),
    platforms: getPlatforms(platformGroup),
    customPlatform: customPlatformInput.value
  });

  // setTimeout 0 : on laisse les autres handlers mettre le state à jour avant de sauvegarder
  const saveSoon = () => {
    if (isRestoring) return;
    setTimeout(() => saveForm(getFormSnapshot()), 0);
  };

  // Ne met la valeur que si l'option existe encore (ex : plateforme supprimée entre-temps)
  const setSelectValue = (select, value) => {
    if (value && Array.from(select.options).some(opt => opt.value === value)) {
      select.value = value;
      return true;
    }
    return false;
  };

  // Remplit le formulaire avec la dernière recherche.
  // On déclenche "change" sur les selects pour réutiliser la logique existante
  // (plateformes du pays, affichage de la bonne section de localisation...)
  const restoreForm = (saved) => {
    if (!saved) return;
    isRestoring = true;

    productInput.value = saved.product || '';
    productInput.dispatchEvent(new Event('input')); // prévient le bloc "Termes du catalogue"
    setSelectValue(companyTypeSelect, saved.companyType);
    setSelectValue(precisionSelect, saved.precision);

    // PAYS -> recharge plateformes + types de localisation
    if (saved.country !== countrySelect.value && setSelectValue(countrySelect, saved.country)) {
      countrySelect.dispatchEvent(new Event('change'));
    }

    // TYPE DE LOCALISATION -> affiche la bonne section
    if (setSelectValue(locationTypeSelect, saved.locationType)) {
      locationTypeSelect.dispatchEvent(new Event('change'));
    }

    // LIEUX SÉLECTIONNÉS -> remis dans le state puis affichés en tags
    (saved.selectedLocations || []).forEach(location => state.selectedLocations.add(location));
    if (saved.locationType === 'region') {
      updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch);
    } else if (saved.locationType === 'department' || saved.locationType === 'province') {
      updateTags(departmentTagsContainer, state.selectedLocations, renderCheckboxes, departmentSearch);
    } else if (saved.locationType === 'commune') {
      // Ancien format sauvegardé : une seule ville, dans "commune"
      if (saved.commune) state.selectedLocations.add(saved.commune);
      updateCommuneTags();
    }

    // PLATEFORME (+ champ perso si besoin)
    // Ancien format sauvegardé : un seul site, dans "platform"
    setPlatforms(platformGroup, saved.platforms || [saved.platform]);
    handlePlatformChange(platformGroup, customPlatformInput);
    customPlatformInput.value = saved.customPlatform || '';

    isRestoring = false;
  };

  // Sauvegarde à chaque modif du formulaire
  popupContainer.addEventListener('input', saveSoon);
  popupContainer.addEventListener('input', hideError);
  popupContainer.addEventListener('change', saveSoon);

  // Le × des tags bloque la propagation du clic -> on l'écoute en phase de capture
  popupContainer.addEventListener('click', (e) => {
    if (e.target.classList.contains('tag-close')) saveSoon();
  }, true);

  // ===== COPIER L'URL =====
  copySearchBtn.addEventListener('click', async function () {
    const query = searchUrlTextarea.value.trim();
    const url = query ? toGoogleUrl(query) : '';
    if (!url) return;

    try {
      await navigator.clipboard.writeText(url);
      copySearchBtn.textContent = 'Copié ✓';
      copySearchBtn.classList.add('copied');
    } catch (e) {
      // Plan B : on sélectionne le texte, l'utilisateur fait Ctrl+C
      searchUrlTextarea.select();
      copySearchBtn.textContent = 'Ctrl+C';
    }

    setTimeout(() => {
      copySearchBtn.textContent = 'Copier le lien';
      copySearchBtn.classList.remove('copied');
    }, 1500);
  });

  // ===== RÉINITIALISER =====
  // Vide la mémoire puis recharge le popup -> formulaire vierge comme à l'origine
  resetBtn.addEventListener('click', async function () {
    await clearForm();
    window.location.reload();
  });

  // ✅ INIT COUNTRIES
  populateCountries(countrySelect, locationTypeSelect);
  
  // ✅ INIT LOCATION TYPES APRÈS UN DELAI
  setTimeout(() => {
    populateLocationTypes(locationTypeSelect, 
      () => updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch),
      (s) => renderCheckboxes(regionCheckboxes, s, state.selectedLocations, 
        () => updateTags(regionTagsContainer, state.selectedLocations, renderCheckboxes, regionSearch), 
        regionSearch)
    );

    // RESTAURER LA DERNIÈRE RECHERCHE (après l'init, sinon elle serait effacée)
    loadForm().then(restoreForm);
  }, 100);

  // Remplit le formulaire avec une nouvelle recherche (utilisé par la recherche intelligente)
  const fillForm = (search) => {
    hideError();
    searchUrlContainer.style.display = 'none'; // l'ancien résultat ne correspond plus

    // Repart de "Tout le pays" : restoreForm ne vide pas les lieux déjà choisis
    locationTypeSelect.value = '';
    locationTypeSelect.dispatchEvent(new Event('change'));

    restoreForm(search);
    saveSoon();
  };

  return { getForm: getFormSnapshot, fillForm, generate };
}
