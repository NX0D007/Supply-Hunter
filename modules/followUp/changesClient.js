// ===== DEMANDE DE SUIVI -> MODIFICATIONS =====
// L'IA ne réécrit pas le formulaire : elle dit seulement quoi changer.
// C'est applyChanges.js qui modifie les champs, le reste ne peut donc pas bouger.

import companyKeywords from '../../data/keywords/companyKeywords.js';
import { getCountryData, getCountryList } from '../../data/countries/index.js';
import { getPlatformLabels } from '../platforms/index.js';
import { OTHER_COUNTRY } from '../smartSearch/aiClient.js';
import { askGroq } from '../smartSearch/groq.js';
import { cleanDepartmentName } from '../LocationSelector/LocationManager.js';

export const UNCHANGED = 'inchangé';
export const ANY_TYPE = 'tous';

const COMPANY_TYPES = Object.keys(companyKeywords.france);

const NAMES = { type: 'array', items: { type: 'string' } };
const listChange = (...allActions) => ({
  type: 'object',
  properties: {
    action: { type: 'string', enum: [UNCHANGED, 'modifier', 'remplacer', ...allActions] },
    add: NAMES,
    remove: NAMES
  },
  required: ['action', 'add', 'remove'],
  additionalProperties: false
});

const RESPONSE_SCHEMA = {
  type: 'object',
  properties: {
    products: listChange(),
    companyType: { type: 'string', enum: [UNCHANGED, ...COMPANY_TYPES, ANY_TYPE] },
    country: { type: 'string', enum: [UNCHANGED, ...getCountryList(), OTHER_COUNTRY] },
    places: listChange('tout le pays'),
    sites: listChange('tous les sites')
  },
  required: ['products', 'companyType', 'country', 'places', 'sites'],
  additionalProperties: false
};

const SYSTEM_PROMPT = `Un formulaire de recherche de fournisseurs est déjà rempli. L'utilisateur demande une modification en français. Tu dis seulement ce qui change.
- Tout ce que la demande ne cite pas est "${UNCHANGED}", avec add et remove vides.
- action "modifier" : garde la liste du formulaire, avec add ("ajoute", "aussi", "en plus") et remove ("enlève", "sans", "pas"). "Remplace A par B" : B dans add, A dans remove.
- action "remplacer" : oublie la liste du formulaire et prend seulement add. Pour "plutôt", "finalement", "à la place", "seulement", ou une nouvelle valeur seule.
- add et remove : seulement les éléments cités dans la demande. N'invente rien.
- products : noms de produits au singulier, sans synonyme.
- companyType : le nouveau type de fournisseur. "${ANY_TYPE}" si l'utilisateur veut tous les types.
- country : seulement si un pays, ou un lieu d'un autre pays que celui du formulaire, est cité. "${OTHER_COUNTRY}" pour un pays autre que ${getCountryList().join(' et ')}.
- places : régions, départements, provinces ou villes, sans le pays. "tout le pays" pour ne plus limiter à un lieu.
- sites : sites ou annuaires où chercher. "tous les sites" si l'utilisateur les veut tous.
- Si la demande ne modifie pas la recherche, tout est "${UNCHANGED}".`;

const NOTHING = { action: UNCHANGED, add: [], remove: [] };
const NO_CHANGE = { products: NOTHING, companyType: UNCHANGED, country: UNCHANGED, places: NOTHING, sites: NOTHING };

const describeForm = ({ product, companyType, precision, country, selectedLocations, platforms, customPlatform }) => JSON.stringify({
  products: product.split(',').map(name => name.trim()).filter(Boolean),
  companyType: precision === 'large' ? ANY_TYPE : companyType,
  country,
  places: selectedLocations.map(cleanDepartmentName),
  sites: getPlatformLabels(country, platforms, customPlatform)
});

const toQuestion = (form, request) => `Formulaire : ${describeForm(form)}\nDemande : ${request}`;

// Exemples montrés à l'IA. Ne pas reprendre ici les phrases de evals/followUpCases.js : le test serait faussé.
const EXAMPLE_FORM = {
  product: 'sac poubelle',
  companyType: 'Fabricant',
  precision: 'souple',
  country: 'France',
  selectedLocations: ['Finistère (29)'],
  platforms: [getCountryData('France').platforms[0].value],
  customPlatform: ''
};
const EXAMPLES = [
  ['finalement en Alsace', { places: { action: 'remplacer', add: ['Alsace'], remove: [] } }],
  ['rajoute aussi le Morbihan et cherche sur infogreffe', {
    places: { action: 'modifier', add: ['Morbihan'], remove: [] },
    sites: { action: 'remplacer', add: ['infogreffe'], remove: [] }
  }],
  ['pas de sacs, mets des gants à la place', { products: { action: 'modifier', add: ['gant'], remove: ['sac poubelle'] } }],
  ['pas de fabricants, des négociants à Charleroi', {
    companyType: 'Négociant',
    country: 'Belgique',
    places: { action: 'remplacer', add: ['Charleroi'], remove: [] }
  }],
  ['ok super', {}]
].map(([request, changes]) => [toQuestion(EXAMPLE_FORM, request), { ...NO_CHANGE, ...changes }]);

export function extractChanges(form, request, apiKey) {
  return askGroq({
    system: SYSTEM_PROMPT,
    examples: EXAMPLES,
    question: toQuestion(form, request),
    schemaName: 'search_changes',
    schema: RESPONSE_SCHEMA
  }, apiKey);
}
