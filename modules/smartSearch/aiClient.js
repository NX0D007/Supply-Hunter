// ===== APPEL À L'IA (GROQ) =====
// Transforme une phrase en français en données simples { products, companyType, ... }.
// Doc : https://console.groq.com/docs/structured-outputs
// Ce module ne connaît ni le DOM ni les listes de lieux (voir resolveSearch.js).

import companyKeywords from '../../data/keywords/companyKeywords.js';
import { getCountryList } from '../../data/countries/index.js';

export const NOT_SPECIFIED = 'non précisé';
export const OTHER_COUNTRY = 'pays étranger';

const API_URL = 'https://api.groq.com/openai/v1/chat/completions';
export const MODEL = 'openai/gpt-oss-20b';
const TIMEOUT_MS = 20000;
const COMPANY_TYPES = Object.keys(companyKeywords.france);

// Erreur dont le message peut être montré à l'utilisateur
export class AiError extends Error {
  constructor(message, { isKeyProblem = false } = {}) {
    super(message);
    this.isKeyProblem = isKeyProblem;
  }
}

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
].flatMap(([text, answer]) => [
  { role: 'user', content: text },
  { role: 'assistant', content: JSON.stringify(answer) }
]);

function errorForStatus(status) {
  if (status === 401) {
    return new AiError('Clé Groq refusée. Vérifiez-la ou créez-en une nouvelle.', { isKeyProblem: true });
  }
  if (status === 429) {
    return new AiError('Limite gratuite de Groq atteinte. Réessayez plus tard.');
  }
  return new AiError('L\'IA n\'a pas pu répondre. Réessayez, ou remplissez le formulaire ci-dessous.');
}

export async function extractCriteria(description, apiKey) {
  let response;
  try {
    response = await fetch(API_URL, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${apiKey}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        model: MODEL,
        messages: [
          { role: 'system', content: SYSTEM_PROMPT },
          ...EXAMPLES,
          { role: 'user', content: description }
        ],
        temperature: 0,
        reasoning_effort: 'low', // une extraction simple : la vitesse d'abord
        include_reasoning: false,
        response_format: {
          type: 'json_schema',
          json_schema: { name: 'supplier_search', strict: true, schema: RESPONSE_SCHEMA }
        }
      }),
      signal: AbortSignal.timeout(TIMEOUT_MS)
    });
  } catch (e) {
    console.error(e);
    throw new AiError('Impossible de joindre l\'IA. Vérifiez votre connexion internet.');
  }

  if (!response.ok) {
    console.error('Groq', response.status, await response.text());
    throw errorForStatus(response.status);
  }

  try {
    const data = await response.json();
    return JSON.parse(data.choices[0].message.content);
  } catch (e) {
    console.error(e);
    throw errorForStatus(response.status);
  }
}
