// ===== NOTATION =====
// Compare le formulaire obtenu au résultat attendu, champ par champ.

import { getCountryData } from '../data/countries/index.js';
import { applyChanges } from '../modules/followUp/applyChanges.js';
import { CUSTOM } from '../modules/platforms/index.js';
import { normalize, resolveSearch } from '../modules/smartSearch/resolveSearch.js';

export const FIELDS = {
  product: 'Produit',
  companyType: 'Type de fournisseur',
  country: 'Pays',
  places: 'Lieux',
  site: 'Sites'
};

const DEFAULT_COUNTRY = 'France';
const DEFAULT_SITE = getCountryData(DEFAULT_COUNTRY).platforms[0].value;
const ANY_TYPE = 'tous';

// "Gants jetables" et "gant jetable" sont le même produit
const singular = (text) => normalize(text).split(' ').map(word => word.replace(/(?<=..)[sx]$/, '')).join(' ');
const sameList = (a, b) => a.map(normalize).sort().join('|') === b.map(normalize).sort().join('|');

const splitProducts = (product) => product.split(',').map(singular);

// Formulaire de l'extension -> valeurs à comparer
const toValues = (form, isAnyType) => ({
  product: form.product,
  companyType: isAnyType ? ANY_TYPE : form.companyType,
  country: form.country,
  places: form.selectedLocations,
  site: form.platforms.map(value => value === CUSTOM ? form.customPlatform : value)
});

// Renvoie { fields: { product: true, ... }, isCorrect, expected, result, refusal }.
// getValues lance une erreur si la demande est refusée.
function compare({ refused }, expected, getValues, isSameProduct) {
  let result = {};
  let refusal;
  try {
    result = getValues();
  } catch (e) {
    refusal = e.message;
  }
  if (refused) return { fields: {}, isCorrect: Boolean(refusal), expected: null, result, refusal };

  // Demande refusée à tort : tous les champs sont faux
  if (refusal) {
    const fields = Object.fromEntries(Object.keys(FIELDS).map(name => [name, false]));
    return { fields, isCorrect: false, expected, result, refusal };
  }
  const fields = {
    product: isSameProduct(expected.product, result.product),
    companyType: expected.companyType === result.companyType,
    country: expected.country === result.country,
    places: sameList(expected.places, result.places),
    site: sameList(expected.site, result.site)
  };
  return { fields, isCorrect: Object.values(fields).every(Boolean), expected, result };
}

// Recherche intelligente : formulaire que l'extension remplirait, en partant d'un formulaire vide
export function scoreCase(testCase, criteria) {
  const expected = {
    product: testCase.product,
    companyType: testCase.companyType || ANY_TYPE,
    country: testCase.country || DEFAULT_COUNTRY,
    places: testCase.places || [],
    site: [testCase.site || DEFAULT_SITE]
  };
  const getValues = () => {
    const emptyForm = { country: DEFAULT_COUNTRY, platforms: [DEFAULT_SITE], customPlatform: '' };
    const { form, anyCompanyType } = resolveSearch(criteria, testCase.text, emptyForm);
    return toValues(form, anyCompanyType);
  };
  // Seul le premier produit compte : les suivants sont des synonymes
  const isSameProduct = (accepted, product) => accepted.some(name => singular(name) === splitProducts(product)[0]);
  return compare(testCase, expected, getValues, isSameProduct);
}

// Demande de suivi : les champs non cités doivent garder la valeur de départ
export function scoreFollowUp(testCase, changes) {
  const { from } = testCase;
  const start = toValues(from, from.precision === 'large');
  const withoutCode = (places) => places.map(place => from.locationType === 'commune' ? place.replace(/ \(.*$/, '') : place);
  const expected = {
    product: [testCase.product || start.product],
    companyType: testCase.companyType || start.companyType,
    country: testCase.country || start.country,
    places: testCase.places || withoutCode(start.places),
    site: testCase.sites || start.site
  };
  const getValues = () => {
    const { form } = applyChanges(changes, testCase.text, from);
    const values = toValues(form, form.precision === 'large');
    return { ...values, places: withoutCode(values.places) };
  };
  const isSameProduct = ([wanted], product) => sameList(splitProducts(wanted), splitProducts(product));
  return compare(testCase, expected, getValues, isSameProduct);
}
