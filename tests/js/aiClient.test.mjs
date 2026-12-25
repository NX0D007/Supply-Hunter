// Run from the repository root:  node --test tests/js/aiClient.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  AiClientError,
  DEFAULT_API_BASE,
  checkHealth,
  inputNote,
  loadApiBase,
  mergeTermsIntoProduct,
  normalizeApiBase,
  optimizeProduct,
  primaryTerm,
  saveApiBase,
  toViewModel,
} from '../../utils/aiClient.js';

// Real responses captured from POST /api/v1/optimize with include_retrieval=true.
const COTTON_FR = {
  normalized_product: 'tissu en coton industriel',
  extracted_terms: ['tissu', 'en', 'coton', 'industriel'],
  language: 'fr',
  method: 'deterministic_baseline',
  detected_category: 'Textiles',
  suggestions: [],
  warnings: [],
  equivalent_terms: [
    { term: 'cotton', language: 'en', source: 'curated_terminology' },
    { term: 'قطن', language: 'ar', source: 'curated_terminology' },
  ],
  retrieval: {
    status: 'accepted', product_id: 'textiles-cotton', canonical_name: 'cotton',
    verification_status: 'source_checked', matched_term: 'coton', match_type: 'phrase',
    ranking_score: 0.9425, threshold: 0.8, score_margin: null,
    candidates: [{ product_id: 'textiles-cotton', canonical_name: 'cotton', category: 'Textiles',
      matched_term: 'coton', match_type: 'phrase', ranking_score: 0.9425 }],
  },
};

const AMBIGUOUS = {
  normalized_product: 'coton carton', extracted_terms: ['coton', 'carton'], language: null,
  method: 'deterministic_baseline', detected_category: null, suggestions: [], warnings: [],
  equivalent_terms: [],
  retrieval: {
    status: 'ambiguous', product_id: null, canonical_name: null, verification_status: null,
    matched_term: null, match_type: null, ranking_score: null, threshold: 0.8, score_margin: 0,
    candidates: [
      { product_id: 'packaging-paperboard', canonical_name: 'paperboard', category: 'Packaging',
        matched_term: 'carton', match_type: 'phrase', ranking_score: 0.945 },
      { product_id: 'textiles-cotton', canonical_name: 'cotton', category: 'Textiles',
        matched_term: 'coton', match_type: 'phrase', ranking_score: 0.945 },
    ],
  },
};

const UNKNOWN = {
  normalized_product: 'laptop', extracted_terms: ['laptop'], language: null,
  method: 'deterministic_baseline', detected_category: null, suggestions: [], warnings: [],
  equivalent_terms: [],
  retrieval: { status: 'no_candidate', product_id: null, canonical_name: null, verification_status: null,
    matched_term: null, match_type: null, ranking_score: null, threshold: 0.8, score_margin: null, candidates: [] },
};

const fakeResponse = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body });

test('accepted result shows FR/EN terms only, with match details', () => {
  const view = toViewModel(COTTON_FR);
  assert.equal(view.status, 'accepted');
  assert.equal(view.category, 'Textiles');
  assert.equal(view.matchedTerm, 'coton');
  assert.match(view.matchTypeLabel, /Expression/);
  assert.deepEqual(view.terms.map((t) => [t.term, t.languageLabel, t.kind]), [['cotton', 'EN', 'equivalent']]);
  assert.equal(view.needsReview, false);
});

test('ambiguous result offers no terms and lists candidates', () => {
  const view = toViewModel(AMBIGUOUS);
  assert.equal(view.status, 'ambiguous');
  assert.equal(view.category, null);
  assert.deepEqual(view.terms, []);
  assert.deepEqual(view.candidates.map((c) => c.name), ['paperboard', 'cotton']);
  assert.match(view.message, /Plusieurs produits/);
});

test('unknown product is explained, nothing invented', () => {
  const view = toViewModel(UNKNOWN);
  assert.equal(view.status, 'no_candidate');
  assert.deepEqual(view.terms, []);
  assert.deepEqual(view.candidates, []);
  assert.match(view.message, /absent du catalogue/);
});

test('needs_native_review is surfaced', () => {
  const data = structuredClone(COTTON_FR);
  data.retrieval.verification_status = 'needs_native_review';
  assert.equal(toViewModel(data).needsReview, true);
});

test('accepted with no extra terms says so honestly', () => {
  const data = structuredClone(COTTON_FR);
  data.equivalent_terms = [];
  assert.match(toViewModel(data).message, /pas d’autre terme/);
});

test('primaryTerm takes the first comma-separated product', () => {
  assert.equal(primaryTerm('  carton ,  emballage '), 'carton');
  assert.equal(primaryTerm(' , ,'), '');
  assert.equal(primaryTerm('pompe   centrifuge'), 'pompe centrifuge');
});

test('mergeTermsIntoProduct appends without case-insensitive duplicates', () => {
  assert.equal(mergeTermsIntoProduct('carton', ['paperboard', 'Carton', 'cardboard']), 'carton, paperboard, cardboard');
  assert.equal(mergeTermsIntoProduct('', ['cotton']), 'cotton');
  assert.equal(mergeTermsIntoProduct('Blé, ', ['blé', 'wheat']), 'Blé, wheat');
});

test('normalizeApiBase validates and trims the server address', () => {
  assert.equal(normalizeApiBase(''), DEFAULT_API_BASE);
  assert.equal(normalizeApiBase(' http://127.0.0.1:8000/ '), 'http://127.0.0.1:8000');
  assert.throws(() => normalizeApiBase('not a url'), AiClientError);
  assert.throws(() => normalizeApiBase('ftp://example.com'), AiClientError);
});

test('api base is loaded from and saved to storage', async () => {
  const store = {};
  const storage = { get: async (key) => ({ [key]: store[key] }), set: async (obj) => Object.assign(store, obj) };
  assert.equal(await loadApiBase(storage), DEFAULT_API_BASE);
  await saveApiBase('http://localhost:8000/', storage);
  assert.equal(await loadApiBase(storage), 'http://localhost:8000');
  assert.equal(await loadApiBase(undefined), DEFAULT_API_BASE);
});

test('optimizeProduct sends the opt-in request body', async () => {
  let captured;
  const fetchImpl = async (url, options) => { captured = { url, options }; return fakeResponse(200, COTTON_FR); };
  const data = await optimizeProduct('http://127.0.0.1:8000', 'coton', 'fr', { fetchImpl });
  assert.equal(captured.url, 'http://127.0.0.1:8000/api/v1/optimize');
  assert.equal(captured.options.method, 'POST');
  assert.deepEqual(JSON.parse(captured.options.body), { product_name: 'coton', include_retrieval: true, language: 'fr' });
  assert.equal(data.retrieval.status, 'accepted');
});

test('auto language omits the language field', async () => {
  let body;
  const fetchImpl = async (_url, options) => { body = JSON.parse(options.body); return fakeResponse(200, UNKNOWN); };
  await optimizeProduct('http://x', 'laptop', null, { fetchImpl });
  assert.equal('language' in body, false);
});

test('network failure becomes a friendly network error', async () => {
  const fetchImpl = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(optimizeProduct('http://x', 'a', null, { fetchImpl }),
    (error) => error instanceof AiClientError && error.kind === 'network' && /injoignable/.test(error.message));
});

test('slow server times out', async () => {
  const fetchImpl = (_url, { signal }) => new Promise((_resolve, reject) => {
    signal.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' })));
  });
  await assert.rejects(optimizeProduct('http://x', 'a', null, { fetchImpl, timeoutMs: 20 }),
    (error) => error.kind === 'timeout');
});

test('HTTP 422 and 500 are mapped to readable errors', async () => {
  await assert.rejects(optimizeProduct('http://x', 'a', null, { fetchImpl: async () => fakeResponse(422, {}) }),
    (error) => error.kind === 'validation');
  await assert.rejects(optimizeProduct('http://x', 'a', null, { fetchImpl: async () => fakeResponse(500, {}) }),
    (error) => error.kind === 'http' && /500/.test(error.message));
});

test('input notes explain v4 adjustments, and stay empty otherwise', () => {
  assert.equal(inputNote({ query_variant: 'original', subsumption_resolved: false }), null);
  assert.equal(inputNote({ query_variant: 'accent_folded' }), 'Accents ignorés');
  assert.equal(inputNote({ query_variant: 'hyphen_split', subsumption_resolved: true }),
    'Tirets ignorés · Expression la plus longue retenue');
  assert.equal(inputNote(undefined), null);
  const data = structuredClone(COTTON_FR);
  data.retrieval.query_variant = 'accent_folded';
  assert.equal(toViewModel(data).inputNote, 'Accents ignorés');
  assert.equal(toViewModel(AMBIGUOUS).inputNote, null);
});

test('checkHealth reads the status field', async () => {
  assert.equal(await checkHealth('http://x', { fetchImpl: async () => fakeResponse(200, { status: 'ok', model_loaded: false }) }), true);
  assert.equal(await checkHealth('http://x', { fetchImpl: async () => fakeResponse(200, { status: 'down' }) }), false);
});
