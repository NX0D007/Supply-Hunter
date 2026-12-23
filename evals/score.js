// ===== NOTATION =====
// Compare le formulaire obtenu au résultat attendu, champ par champ.

import { getCountryData } from '../data/countries/index.js';
import { normalize, resolveSearch } from '../modules/smartSearch/resolveSearch.js';

export const FIELDS = {
  product: 'Produit',
  companyType: 'Type de fournisseur',
  country: 'Pays',
  places: 'Lieux',
  site: 'Site'
};

const DEFAULT_COUNTRY = 'France';
const DEFAULT_SITE = getCountryData(DEFAULT_COUNTRY).platforms[0].value;
const ANY_TYPE = 'tous';

// "Gants jetables" et "gant jetable" sont le même produit
const singular = (text) => normalize(text).split(' ').map(word => word.replace(/(?<=..)[sx]$/, '')).join(' ');
const sameList = (a, b) => a.map(normalize).sort().join('|') === b.map(normalize).sort().join('|');

// Formulaire que l'extension remplirait, en partant d'un formulaire vide,
// ou { refusal: message } si la demande est refusée
function getResult(criteria, text) {
  const emptyForm = { country: DEFAULT_COUNTRY, platform: DEFAULT_SITE, customPlatform: '' };
  let search;
  try {
    search = resolveSearch(criteria, text, emptyForm);
  } catch (e) {
    return { refusal: e.message };
  }

  const { form, anyCompanyType } = search;
  return {
    product: form.product,
    companyType: anyCompanyType ? ANY_TYPE : form.companyType,
    country: form.country,
    places: form.commune ? [form.commune] : form.selectedLocations,
    site: form.platform === 'custom' ? form.customPlatform : form.platform
  };
}

// Renvoie { fields: { product: true, ... }, isCorrect, expected, result, refusal }
export function scoreCase(testCase, criteria) {
  const { refusal, ...result } = getResult(criteria, testCase.text);

  if (testCase.refused) return { fields: {}, isCorrect: Boolean(refusal), expected: null, result, refusal };

  const expected = {
    product: testCase.product,
    companyType: testCase.companyType || ANY_TYPE,
    country: testCase.country || DEFAULT_COUNTRY,
    places: testCase.places || [],
    site: testCase.site || DEFAULT_SITE
  };
  // Demande refusée à tort : tous les champs sont faux
  if (refusal) {
    const fields = Object.fromEntries(Object.keys(FIELDS).map(name => [name, false]));
    return { fields, isCorrect: false, expected, result, refusal };
  }

  const mainProduct = result.product.split(',')[0];
  const fields = {
    product: expected.product.some(name => singular(name) === singular(mainProduct)),
    companyType: expected.companyType === result.companyType,
    country: expected.country === result.country,
    places: sameList(expected.places, result.places),
    site: expected.site === result.site
  };
  return { fields, isCorrect: Object.values(fields).every(Boolean), expected, result };
}
