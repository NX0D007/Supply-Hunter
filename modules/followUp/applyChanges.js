// ===== MODIFICATIONS -> FORMULAIRE =====
// Applique au formulaire les changements donnés par l'IA (voir changesClient.js).
// Un champ non cité garde exactement sa valeur. Aucun accès au DOM ici.

import { getCountryData } from '../../data/countries/index.js';
import { NOT_SPECIFIED } from '../smartSearch/aiClient.js';
import {
  countryError,
  findListedPlace,
  findSite,
  isWrittenSite,
  normalizePlace,
  normalize,
  removeCountryNames,
  resolveCountry,
  resolvePlaces,
  resolveProducts
} from '../smartSearch/resolveSearch.js';
import { cleanDepartmentName } from '../LocationSelector/LocationManager.js';
import { CUSTOM } from '../platforms/index.js';
import { ANY_TYPE, UNCHANGED } from './changesClient.js';

const splitProducts = (product) => product.split(',').map(name => name.trim()).filter(Boolean);

// Les fonctions change... partent de la valeur actuelle, retirent "remove" puis ajoutent "add".
// action "remplacer" = partir d'une liste vide.

function changeProducts({ action, add, remove }, form) {
  if (action === UNCHANGED) return form.product;
  const removed = remove.map(normalize);
  const kept = action === 'remplacer' ? [] : splitProducts(form.product).filter(name => !removed.includes(normalize(name)));
  // Une recherche a toujours au moins un produit
  return resolveProducts([...kept, ...add]).join(', ') || form.product;
}

function changePlaces({ action, add, remove }, form, country, request) {
  if (action === 'tout le pays') return { locationType: '', selectedLocations: [], ignored: [] };

  const countryData = getCountryData(country);
  const isPlace = (label, name) => {
    const listed = findListedPlace(name, countryData);
    return (listed && listed.value === label) || normalizePlace(cleanDepartmentName(label)) === normalizePlace(name);
  };
  // Changement de pays : les anciens lieux n'existent plus
  const current = country === form.country ? form.selectedLocations : [];
  const toResult = (selectedLocations, locationType, ignored) =>
    ({ selectedLocations, locationType: selectedLocations.length > 0 ? locationType : '', ignored });
  if (action === UNCHANGED) return toResult(current, form.locationType, []);

  const removed = action === 'remplacer' ? [] : remove;
  const kept = action === 'remplacer' ? [] : current.filter(label => !removed.some(name => isPlace(label, name)));
  const found = resolvePlaces(add, countryData, request, kept.length > 0 ? form.locationType : '');
  const ignored = [...removed.filter(name => !current.some(label => isPlace(label, name))), ...found.ignored];

  // Aucun nouveau lieu compris : on ne vide pas le champ
  if (add.length > 0 && found.selectedLocations.length === 0) return toResult(current, form.locationType, ignored);
  return toResult([...new Set([...kept, ...found.selectedLocations])], found.locationType, ignored);
}

function changeSites({ action, add, remove }, form, country, request) {
  const countryData = getCountryData(country);
  const available = countryData.platforms.map(({ value }) => value);
  // Changement de pays : on garde les sites qui existent aussi là-bas
  const existing = form.platforms.filter(value => available.includes(value));
  const current = existing.length > 0 ? existing : [available[0]];
  let customPlatform = current.includes(CUSTOM) ? form.customPlatform : '';
  if (action === UNCHANGED) return { platforms: current, customPlatform, ignored: [] };
  if (action === 'tous les sites') {
    return { platforms: available.filter(value => value !== CUSTOM || customPlatform), customPlatform, ignored: [] };
  }

  const ignored = [];
  const platforms = new Set(action === 'remplacer' ? [] : current);
  if (action !== 'remplacer') {
    remove.forEach(name => {
      const site = findSite(name, countryData);
      const isCustom = site && !site.known && site.domain === customPlatform;
      const value = isCustom ? CUSTOM : site && site.known && site.known.value;
      if (!platforms.delete(value)) ignored.push(name);
    });
  }
  add.forEach(name => {
    const site = findSite(name, countryData);
    if (!site || !isWrittenSite(site, request)) ignored.push(name);
    else if (site.known) platforms.add(site.known.value);
    else {
      platforms.add(CUSTOM);
      customPlatform = site.domain; // un seul site personnalisé à la fois
    }
  });

  // Il faut au moins un site
  if (platforms.size === 0) {
    return { platforms: current, customPlatform: current.includes(CUSTOM) ? form.customPlatform : '', ignored: [...add, ...remove] };
  }
  return {
    platforms: available.filter(value => platforms.has(value)),
    customPlatform: platforms.has(CUSTOM) ? customPlatform : '',
    ignored
  };
}

function changeCountry({ country, places }, form, request) {
  const names = places.add;
  // Un lieu déjà dans la liste du pays actuel ne fait pas changer de pays
  const isLocal = names.length > 0 && names.every(name => findListedPlace(name, getCountryData(form.country)));
  if (isLocal && country === UNCHANGED) return form.country;

  const resolved = resolveCountry(country === UNCHANGED ? NOT_SPECIFIED : country, names, request, form.country);
  if (!resolved) throw countryError();
  if (resolved !== form.country && places.action === 'modifier' && names.length > 0 && form.selectedLocations.length > 0) {
    throw new Error(`Une recherche couvre un seul pays à la fois. Écrivez par exemple « plutôt en ${resolved} ».`);
  }
  return resolved;
}

const FIELD_NAMES = [
  ['produit', ({ product }) => product],
  ['type de fournisseur', ({ companyType, precision }) => `${companyType} ${precision}`],
  ['pays', ({ country }) => country],
  ['lieux', ({ selectedLocations }) => selectedLocations.join()],
  ['sites', ({ platforms, customPlatform }) => `${platforms} ${customPlatform}`]
];

// form = formulaire actuel (getForm de domUtils.js), request = phrase de l'utilisateur.
// Renvoie { form, changed, ignored }, ou lance une erreur lisible par l'utilisateur.
export function applyChanges(changes, request, form) {
  const places = { ...changes.places, add: removeCountryNames(changes.places.add) };
  const country = changeCountry({ ...changes, places }, form, request);
  const { ignored: ignoredPlaces, ...location } = changePlaces(places, form, country, request);
  const { ignored: ignoredSites, ...sites } = changeSites(changes.sites, form, country, request);

  const newForm = {
    ...form,
    product: changeProducts(changes.products, form),
    country,
    ...location,
    ...sites
  };
  if (changes.companyType === ANY_TYPE) newForm.precision = 'large';
  else if (changes.companyType !== UNCHANGED) {
    newForm.companyType = changes.companyType;
    newForm.precision = 'souple';
  }

  const changed = FIELD_NAMES.filter(([, read]) => read(newForm) !== read(form)).map(([name]) => name);
  const ignored = [...ignoredPlaces, ...ignoredSites];
  if (changed.length === 0) {
    throw new Error(ignored.length > 0
      ? `Je n'ai pas pu appliquer : ${ignored.join(', ')}. Un formulaire accepte un seul type de lieu (villes, départements ou régions) et au moins un site.`
      : 'Je n\'ai rien trouvé à changer. Essayez « plutôt en Bretagne » ou « ajoute Kompass ».');
  }
  return { form: newForm, changed, ignored };
}
