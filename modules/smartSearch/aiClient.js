// ===== PHRASE -> CRITÈRES =====
// Transforme une phrase en français en données simples { products, companyType, ... }.
// Ce module ne connaît ni le DOM ni les listes de lieux (voir resolveSearch.js).

import companyKeywords from '../../data/keywords/companyKeywords.js';
import { getCountryList } from '../../data/countries/index.js';
import { askGroq } from './groq.js';

export const NOT_SPECIFIED = 'non précisé';
export const OTHER_COUNTRY = 'pays étranger';

const COMPANY_TYPES = Object.keys(companyKeywords.france);

// Forme imposée à la réponse (le mode strict exige que tous les champs soient "required")
const RESPONSE_SCHEMA = {
  type: 'object',
  properties: {
    products: { type: 'array', items: { type: 'string' } },
    companyType: { type: 'string', enum: [...COMPANY_TYPES, NOT_SPECIFIED] },
    country: { type: 'string', enum: [...getCountryList(), OTHER_COUNTRY, NOT_SPECIFIED] },
    places: { type: 'array', items: { type: 'string' } },
    site: { type: 'string' }
  },
  required: ['products', 'companyType', 'country', 'places', 'site'],
  additionalProperties: false
};

const SYSTEM_PROMPT = `Tu extrais les critères d'une recherche de fournisseurs écrite en français.
- products : une liste de noms de produits au singulier.
  1. D'abord le nom complet du produit cherché, avec sa matière, son usage ou son public ("sac poubelle", pas "sac"). Ne le coupe jamais en plusieurs éléments.
  2. Puis 0 à 2 synonymes qui désignent exactement le même produit. Pas de produit voisin, de contenant ou de matière seule. Dans le doute, aucun synonyme.
  Liste vide seulement si aucun produit n'est cité.
- companyType : le type de fournisseur demandé. "${NOT_SPECIFIED}" si la phrase ne le dit pas.
- country : "${getCountryList().join('" ou "')}" si ce pays, ou un de ses lieux, est cité (une région, un numéro de département, un surnom de région...). "${OTHER_COUNTRY}" seulement si un pays étranger est cité. "${NOT_SPECIFIED}" sans aucun lieu.
- places : les régions, départements, provinces ou villes cités, sans le pays. N'ajoute aucun lieu. Liste vide sinon.
- site : le site ou l'annuaire où chercher, s'il est cité, même sans ".com". Texte vide sinon.`;

// Exemples montrés à l'IA. Ne pas reprendre ici les phrases de evals/cases.js : le test serait faussé.
const EXAMPLES = [
  ['je veux un grossiste en sacs poubelle dans le Finistère, sur europages', {
    products: ['sac poubelle', 'sac à déchets'],
    companyType: 'Grossiste',
    country: 'France',
    places: ['Finistère'],
    site: 'europages'
  }],
  ['fabricant de vis en inox en Flandre', {
    products: ['vis en inox', 'vis inoxydable'],
    companyType: 'Fabricant',
    country: 'Belgique',
    places: ['Flandre'],
    site: ''
  }],
  ['besoin de lait pour ma boulangerie', {
    products: ['lait'],
    companyType: NOT_SPECIFIED,
    country: NOT_SPECIFIED,
    places: [],
    site: ''
  }]
];

export function extractCriteria(description, apiKey) {
  return askGroq({
    system: SYSTEM_PROMPT,
    examples: EXAMPLES,
    question: description,
    schemaName: 'supplier_search',
    schema: RESPONSE_SCHEMA
  }, apiKey);
}
