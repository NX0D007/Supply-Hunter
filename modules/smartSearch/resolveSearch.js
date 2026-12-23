// ===== RÉPONSE DE L'IA -> VALEURS DU FORMULAIRE =====
// L'IA comprend la phrase, mais c'est ce fichier qui choisit les valeurs :
// seuls les lieux et sites qui existent dans data/countries sont sélectionnés.
// Aucun accès au DOM ici.

import { getCountryData, getCountryList } from '../../data/countries/index.js';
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
const normalizePlace = (text) => normalize(text)
  .replace(/^(?:(?:en|dans|le|la|les|l) )*(?:(?:region|departement|province) )?(?:(?:de|du|des|d|la|le|les|l) )*/, '');

// Cherche un lieu dans les listes du pays : { type, value } ou null si inconnu (= une ville)
function findListedPlace(place, countryData) {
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
function resolveCountry(country, places, description, currentCountry) {
  const countries = getCountryList();
  const hasListedPlace = (name) => places.some(place => findListedPlace(place, getCountryData(name)));
  const isWritten = (name) => hasWords(description, name);

  if (countries.includes(country) && hasListedPlace(country)) return country;
  const corrected = countries.find(hasListedPlace);
  if (corrected) return corrected;

  if (country === OTHER_COUNTRY) return countries.find(isWritten) || null;
  return country === NOT_SPECIFIED ? currentCountry : country;
}

// Le formulaire accepte un seul type de lieu (et une seule ville) :
// le premier lieu cité décide, les autres sont signalés à l'utilisateur.
function resolvePlaces(places, countryData, description) {
  const result = { locationType: '', selectedLocations: [], commune: '', ignored: [] };

  places.forEach(place => {
    const listed = findListedPlace(place, countryData);
    // Une ville absente de la phrase a été inventée par l'IA
    const type = listed ? listed.type : 'commune';
    const isInvented = !listed && !compact(description).includes(compact(place));
    const isTypeMismatch = result.locationType && result.locationType !== type;

    if (isInvented || isTypeMismatch || result.commune) {
      result.ignored.push(place);
      return;
    }
    result.locationType = type;
    if (!listed) result.commune = place;
    else if (!result.selectedLocations.includes(listed.value)) result.selectedLocations.push(listed.value);
  });

  return result;
}

// Site connu -> option du menu, autre nom de domaine -> champ personnalisé
function resolveSite(site, countryData, description) {
  const labelName = (label) => label.replace(/\(.*$/, '');
  // Un site connu écrit dans la phrase est toujours pris, même si l'IA l'a oublié
  const written = countryData.platforms.find(({ value, label }) => value !== 'custom' && (
    hasWords(description, labelName(label)) || hasWords(description, value)
  ));
  if (written) return { platform: written.value };

  const domain = site.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/\/.*$/, '');
  if (!domain) return {};

  const siteName = (value) => compact(value.replace(/\.[a-z]+$/i, ''));
  const known = countryData.platforms.find(({ value, label }) => value !== 'custom'
    && [siteName(value), compact(labelName(label))].includes(siteName(domain)));

  // Comme pour les villes : un site absent de la phrase a été inventé par l'IA
  const names = [siteName(domain), ...(known ? [compact(labelName(known.label))] : [])];
  const isInvented = !names.some(name => compact(description).includes(name));
  if (isInvented) return {};
  if (known) return { platform: known.value };
  if (/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(domain)) return { platform: 'custom', customPlatform: domain };
  return { ignored: site.trim() };
}

// Les virgules séparent les synonymes et les guillemets sont ajoutés par queryBuilder
function resolveProducts(products) {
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

// current = { country, platform, customPlatform } affichés dans le formulaire.
// Renvoie { form, ignored, anyCompanyType }, ou lance une erreur lisible par l'utilisateur.
export function resolveSearch(criteria, description, current) {
  const products = resolveProducts(criteria.products);
  if (products.length === 0) {
    throw new Error('Je n\'ai pas trouvé de produit. Précisez ce que vous cherchez (ex : emballage carton).');
  }

  const countryNames = getCountryList().map(normalize);
  const places = criteria.places
    .map(place => place.trim())
    .filter(place => normalize(place) && !countryNames.includes(normalizePlace(place)));
  const country = resolveCountry(criteria.country, places, description, current.country);
  if (!country) {
    throw new Error(`SupplyHunter cherche seulement dans ces pays : ${getCountryList().join(', ')}.`);
  }
  const countryData = getCountryData(country);

  const { ignored: ignoredPlaces, ...location } = resolvePlaces(places, countryData, description);
  const { ignored: ignoredSite, ...site } = resolveSite(criteria.site, countryData, description);

  // Aucun site cité : on garde celui du formulaire (s'il existe pour ce pays)
  const keepsCurrentSite = !site.platform && country === current.country;
  const platform = keepsCurrentSite
    ? { platform: current.platform, customPlatform: current.customPlatform }
    : { platform: countryData.platforms[0].value, customPlatform: '', ...site };

  const anyCompanyType = criteria.companyType === NOT_SPECIFIED;
  return {
    form: {
      product: products.join(', '),
      companyType: anyCompanyType ? 'Fabricant' : criteria.companyType,
      precision: anyCompanyType ? 'large' : 'souple',
      country,
      ...location,
      ...platform
    },
    ignored: ignoredSite ? [...ignoredPlaces, ignoredSite] : ignoredPlaces,
    anyCompanyType
  };
}
