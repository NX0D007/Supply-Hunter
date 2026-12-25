// ===== RÉPONSE DE L'IA -> VALEURS DU FORMULAIRE =====
// L'IA comprend la phrase, mais c'est ce fichier qui choisit les valeurs :
// seuls les lieux et sites qui existent dans data/countries sont sélectionnés.
// Aucun accès au DOM ici.

import { getCountryData, getCountryList } from '../../data/countries/index.js';
import { CUSTOM } from '../platforms/index.js';
import { NOT_SPECIFIED, OTHER_COUNTRY } from './aiClient.js';

const MAX_PRODUCTS = 4;

// Noms courants -> nom utilisé dans data/countries (écrits sous forme normalisée)
const PLACE_ALIASES = {
  'paca': "Provence-Alpes-Côte d'Azur",
  'idf': 'Île-de-France',
  'parisienne': 'Île-de-France',
  'rhone alpes': 'Auvergne-Rhône-Alpes',
  'flandre': 'Région flamande',
  'flandres': 'Région flamande',
  'wallonie': 'Région wallonne'
};

// Villes qui portent le nom de leur département ou province.
// Citées avec une autre ville ("Lyon et Paris"), ce sont des villes.
const CITIES_NAMED_LIKE_DEPARTMENTS = ['paris', 'vienne', 'liege', 'namur', 'anvers'];

// "Côte-d'Or (21)" -> "cote d or 21"
export const normalize = (text) => text
  .normalize('NFD')
  .replace(/[\u0300-\u036f]/g, '')
  .toLowerCase()
  .replace(/[^a-z0-9]+/g, ' ')
  .trim();

// Mots entiers seulement : "KBO" n'est pas dans "stock bois"
const hasWords = (text, words) => ` ${normalize(text)} `.includes(` ${normalize(words)} `);

const compact = (text) => normalize(text).replace(/ /g, '');

// "la région de Bretagne" -> "bretagne"
export const normalizePlace = (text) => normalize(text)
  .replace(/^(?:(?:en|dans|le|la|les|l) )*(?:(?:region|departement|province) )?(?:(?:de|du|des|d|la|le|les|l) )*/, '');

// Cherche un lieu dans les listes du pays : { type, value } ou null si inconnu (= une ville)
export function findListedPlace(place, countryData) {
  const alias = PLACE_ALIASES[normalizePlace(place)];
  const wanted = normalizePlace(alias || place);
  const lists = [
    ['region', countryData.regions],
    ['department', countryData.departments],
    ['province', countryData.provinces]
  ];

  for (const [type, list] of lists) {
    const value = (list || []).find(item => {
      const [, name, code] = item.match(/^(.*?)(?: \((\w+)\))?$/);
      return normalizePlace(name) === wanted
        || (code && code.toLowerCase() === wanted.padStart(2, '0'))
        || normalizePlace(item) === wanted;
    });
    if (value) return { type, value };
  }
  return null;
}

// Pays donné par l'IA, corrigé par les lieux et les pays écrits dans la phrase.
// Renvoie null si le pays demandé n'est pas couvert.
export function resolveCountry(country, places, description, currentCountry) {
  const countries = getCountryList();
  const hasListedPlace = (name) => places.some(place => findListedPlace(place, getCountryData(name)));
  const isWritten = (name) => hasWords(description, name);

  if (countries.includes(country) && hasListedPlace(country)) return country;
  const corrected = countries.find(hasListedPlace);
  if (corrected) return corrected;

  if (country === OTHER_COUNTRY) return countries.find(isWritten) || null;
  return country === NOT_SPECIFIED ? currentCountry : country;
}

// Le formulaire accepte un seul type de lieu (des régions, ou des départements, ou des villes...) :
// le premier lieu cité décide, les autres sont signalés à l'utilisateur.
// currentType = type déjà choisi dans le formulaire, quand on ajoute des lieux.
export function resolvePlaces(places, countryData, description, currentType = '') {
  const result = { locationType: currentType, selectedLocations: [], ignored: [] };
  const isCityName = (place) => CITIES_NAMED_LIKE_DEPARTMENTS.includes(normalizePlace(place));
  const isCity = (place) => !findListedPlace(place, countryData);
  const onlyCities = (currentType === 'commune' || places.some(isCity))
    && places.every(place => isCity(place) || isCityName(place));

  places.forEach(place => {
    const listed = onlyCities ? null : findListedPlace(place, countryData);
    // Une ville absente de la phrase a été inventée par l'IA
    const type = listed ? listed.type : 'commune';
    const isInvented = !listed && !compact(description).includes(compact(place));
    const isTypeMismatch = result.locationType && result.locationType !== type;

    if (isInvented || isTypeMismatch) {
      result.ignored.push(place);
      return;
    }
    result.locationType = type;
    const value = listed ? listed.value : place;
    if (!result.selectedLocations.includes(value)) result.selectedLocations.push(value);
  });

  return result;
}

const siteLabel = (label) => label.replace(/\(.*$/, '');
const siteName = (value) => compact(value.replace(/\.[a-z]+$/i, ''));

// "pages jaunes" -> { known } (site du menu), "alibaba.com" -> { domain } (site personnalisé), sinon null
export function findSite(site, countryData) {
  const domain = site.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/\/.*$/, '');
  if (!domain) return null;
  const known = countryData.platforms.find(({ value, label }) => value !== CUSTOM
    && [siteName(value), compact(siteLabel(label))].includes(siteName(domain)));
  if (known) return { known, domain };
  return /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(domain) ? { domain } : null;
}

// Comme pour les villes : un site absent de la phrase a été inventé par l'IA
export function isWrittenSite({ known, domain }, description) {
  const names = [siteName(domain), ...(known ? [siteName(known.value), compact(siteLabel(known.label))] : [])];
  return names.some(name => compact(description).includes(name));
}

// Sites cités dans la phrase : { platforms, customPlatform }, vide si aucun
function resolveSites(site, countryData, description) {
  // Un site connu écrit dans la phrase est toujours pris, même si l'IA l'a oublié
  const platforms = countryData.platforms
    .filter(({ value, label }) => value !== CUSTOM
      && (hasWords(description, siteLabel(label)) || hasWords(description, value)))
    .map(({ value }) => value);

  const found = findSite(site, countryData);
  if (!found) {
    const isWritten = normalize(site) && compact(description).includes(compact(site));
    return platforms.length === 0 && isWritten ? { platforms, ignored: site.trim() } : { platforms };
  }
  if (!isWrittenSite(found, description)) return { platforms };
  if (!found.known) return { platforms: [...platforms, CUSTOM], customPlatform: found.domain };
  if (!platforms.includes(found.known.value)) platforms.push(found.known.value);
  return { platforms };
}

// Les virgules séparent les synonymes et les guillemets sont ajoutés par queryBuilder
export function resolveProducts(products) {
  const seen = new Set();
  return products
    .map(product => product.replace(/[",()]/g, ' ').replace(/\s+/g, ' ').trim())
    .filter(product => {
      const key = normalize(product);
      if (!key || seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .slice(0, MAX_PRODUCTS);
}

export const countryError = () =>
  new Error(`SupplyHunter cherche seulement dans ces pays : ${getCountryList().join(', ')}.`);

// Le pays a son propre champ : "France" n'est pas un lieu
export function removeCountryNames(places) {
  const countryNames = getCountryList().map(normalize);
  return places
    .map(place => place.trim())
    .filter(place => normalize(place) && !countryNames.includes(normalizePlace(place)));
}

// current = { country, platforms, customPlatform } affichés dans le formulaire.
// Renvoie { form, ignored, anyCompanyType }, ou lance une erreur lisible par l'utilisateur.
export function resolveSearch(criteria, description, current) {
  const products = resolveProducts(criteria.products);
  if (products.length === 0) {
    throw new Error('Je n\'ai pas trouvé de produit. Précisez ce que vous cherchez (ex : emballage carton).');
  }

  const places = removeCountryNames(criteria.places);
  const country = resolveCountry(criteria.country, places, description, current.country);
  if (!country) throw countryError();
  const countryData = getCountryData(country);

  const { ignored: ignoredPlaces, ...location } = resolvePlaces(places, countryData, description);
  const { ignored: ignoredSite, ...sites } = resolveSites(criteria.site, countryData, description);

  // Aucun site cité : on garde ceux du formulaire (s'ils existent pour ce pays)
  const hasSites = sites.platforms.length > 0;
  const keepsCurrentSites = !hasSites && country === current.country;
  const defaultSites = keepsCurrentSites
    ? { platforms: current.platforms, customPlatform: current.customPlatform }
    : { platforms: [countryData.platforms[0].value], customPlatform: '' };

  const anyCompanyType = criteria.companyType === NOT_SPECIFIED;
  return {
    form: {
      product: products.join(', '),
      companyType: anyCompanyType ? 'Fabricant' : criteria.companyType,
      precision: anyCompanyType ? 'large' : 'souple',
      country,
      ...location,
      ...defaultSites,
      ...(hasSites ? { customPlatform: '', ...sites } : {})
    },
    ignored: ignoredSite ? [...ignoredPlaces, ignoredSite] : ignoredPlaces,
    anyCompanyType
  };
}
