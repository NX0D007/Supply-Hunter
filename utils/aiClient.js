// ===== SUPPLYHUNTER AI : CLIENT DU BACKEND =====
// Parle à l'API FastAPI (ai_engine) et transforme sa réponse en données
// faciles à afficher. Aucune dépendance au DOM : testable avec `node --test`.

export const DEFAULT_API_BASE = 'http://127.0.0.1:8000';
export const DISPLAY_LANGUAGES = ['fr', 'en'];
export const REQUEST_TIMEOUT_MS = 5000;

const STORAGE_KEY = 'supplyhunterApiBase';

export class AiClientError extends Error {
  // kind : 'network' | 'timeout' | 'http' | 'validation' | 'config'
  constructor(kind, message) {
    super(message);
    this.name = 'AiClientError';
    this.kind = kind;
  }
}

// ----- Configuration (adresse du backend) -----

export function normalizeApiBase(value) {
  const trimmed = String(value || '').trim().replace(/\/+$/, '');
  if (!trimmed) return DEFAULT_API_BASE;
  let url;
  try {
    url = new URL(trimmed);
  } catch {
    throw new AiClientError('config', 'Adresse invalide (ex : http://127.0.0.1:8000).');
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new AiClientError('config', 'L’adresse doit commencer par http:// ou https://.');
  }
  return trimmed;
}

export async function loadApiBase(storage = globalThis.chrome?.storage?.local) {
  if (!storage) return DEFAULT_API_BASE;
  const saved = await storage.get(STORAGE_KEY);
  return saved?.[STORAGE_KEY] || DEFAULT_API_BASE;
}

export async function saveApiBase(value, storage = globalThis.chrome?.storage?.local) {
  const base = normalizeApiBase(value);
  if (storage) await storage.set({ [STORAGE_KEY]: base });
  return base;
}

// ----- Requêtes -----

async function requestJson(url, options, { timeoutMs = REQUEST_TIMEOUT_MS, fetchImpl = globalThis.fetch } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response;
  try {
    response = await fetchImpl(url, { ...options, signal: controller.signal });
  } catch (error) {
    if (error?.name === 'AbortError') {
      throw new AiClientError('timeout', 'Le serveur SupplyHunter AI ne répond pas (délai dépassé).');
    }
    throw new AiClientError('network', 'Serveur SupplyHunter AI injoignable. Est-il démarré ?');
  } finally {
    clearTimeout(timer);
  }

  if (response.status === 422) {
    throw new AiClientError('validation', 'Le produit saisi n’est pas valide pour l’analyse.');
  }
  if (!response.ok) {
    throw new AiClientError('http', `Erreur du serveur SupplyHunter AI (code ${response.status}).`);
  }
  return response.json();
}

export async function checkHealth(apiBase, options) {
  const data = await requestJson(`${apiBase}/health`, { method: 'GET' }, options);
  return data?.status === 'ok';
}

export async function optimizeProduct(apiBase, productName, language, options) {
  const body = { product_name: productName, include_retrieval: true };
  if (language) body.language = language;
  return requestJson(
    `${apiBase}/api/v1/optimize`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    options,
  );
}

// ----- Saisie -----

// "carton, emballage" -> "carton" : on analyse le produit principal.
export function primaryTerm(productValue) {
  return String(productValue || '')
    .split(',')
    .map((term) => term.replace(/\s+/g, ' ').trim())
    .find(Boolean) || '';
}

// Ajoute les termes choisis au champ Produit, sans doublon (casse ignorée).
// Le générateur existant transforme ensuite "a, b" en (a OR b).
export function mergeTermsIntoProduct(productValue, terms) {
  const merged = [];
  const seen = new Set();
  const add = (term) => {
    const clean = String(term || '').replace(/\s+/g, ' ').trim();
    const key = clean.toLocaleLowerCase('fr');
    if (clean && !seen.has(key)) {
      seen.add(key);
      merged.push(clean);
    }
  };
  String(productValue || '').split(',').forEach(add);
  terms.forEach(add);
  return merged.join(', ');
}

// ----- Présentation -----

const MATCH_TYPE_LABELS = {
  exact: 'Correspondance exacte',
  phrase: 'Expression reconnue dans la saisie',
  token: 'Mots reconnus dans la saisie',
  fuzzy: 'Correspondance approchée (faute de frappe probable)',
};

const LANGUAGE_LABELS = { fr: 'FR', en: 'EN', ar: 'AR' };

const QUERY_VARIANT_NOTES = {
  hyphen_split: 'Tirets ignorés',
  accent_folded: 'Accents ignorés',
};

// Explique les ajustements de la saisie faits par le moteur (retrieval v4).
export function inputNote(retrieval) {
  const notes = [];
  if (QUERY_VARIANT_NOTES[retrieval?.query_variant]) notes.push(QUERY_VARIANT_NOTES[retrieval.query_variant]);
  if (retrieval?.subsumption_resolved) notes.push('Expression la plus longue retenue');
  return notes.join(' · ') || null;
}

export function matchTypeLabel(matchType) {
  return MATCH_TYPE_LABELS[matchType] || '';
}

export function languageLabel(code) {
  return LANGUAGE_LABELS[code] || String(code || '').toUpperCase();
}

// Réponse brute de l'API -> ce que le panneau affiche.
// N'invente rien : chaque champ vient de la réponse.
export function toViewModel(data, displayLanguages = DISPLAY_LANGUAGES) {
  const retrieval = data?.retrieval || null;
  const status = retrieval?.status || (data?.detected_category ? 'accepted' : 'no_candidate');
  const keep = (item) => displayLanguages.includes(item.language);

  const terms = [
    ...(data?.equivalent_terms || []).filter(keep).map((item) => ({ ...item, kind: 'equivalent' })),
    ...(data?.suggestions || []).filter(keep).map((item) => ({ ...item, kind: 'synonym' })),
  ].map((item) => ({
    term: item.term,
    language: item.language,
    languageLabel: languageLabel(item.language),
    kind: item.kind,
    kindLabel: item.kind === 'equivalent' ? 'Équivalent catalogue' : 'Synonyme catalogue',
  }));

  const candidates = (retrieval?.candidates || []).map((candidate) => ({
    name: candidate.canonical_name,
    category: candidate.category,
    matchedTerm: candidate.matched_term,
    matchTypeLabel: matchTypeLabel(candidate.match_type),
    rankingScore: candidate.ranking_score,
  }));

  const messages = {
    accepted: terms.length
      ? 'Produit reconnu. Cochez les termes à ajouter à votre recherche.'
      : 'Produit reconnu, mais le catalogue n’a pas d’autre terme à proposer pour l’instant.',
    ambiguous: 'Plusieurs produits correspondent. Précisez votre saisie (aucun résultat n’est choisi à votre place).',
    below_threshold: 'Correspondance trop faible : aucun terme n’est proposé.',
    no_candidate: 'Produit absent du catalogue SupplyHunter AI : aucun terme n’est proposé.',
  };

  return {
    status,
    message: messages[status] || messages.no_candidate,
    category: status === 'accepted' ? data?.detected_category || null : null,
    productName: retrieval?.canonical_name || null,
    matchedTerm: retrieval?.matched_term || null,
    matchTypeLabel: matchTypeLabel(retrieval?.match_type),
    inputNote: status === 'accepted' ? inputNote(retrieval) : null,
    needsReview: retrieval?.verification_status === 'needs_native_review',
    terms: status === 'accepted' ? terms : [],
    candidates,
    rankingScore: retrieval?.ranking_score ?? null,
    threshold: retrieval?.threshold ?? null,
    warnings: data?.warnings || [],
  };
}
