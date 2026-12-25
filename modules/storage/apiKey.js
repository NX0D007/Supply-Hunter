// ===== CLÉ GROQ =====
// La clé reste dans chrome.storage.local, sur l'ordinateur de l'utilisateur.
// Elle n'est jamais écrite dans le code ni envoyée ailleurs qu'à Groq.

const STORAGE_KEY = 'supplyhunter_groqKey';

// chrome.storage n'existe que dans l'extension (voir formMemory.js)
function hasStorage() {
  return typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local;
}

export async function loadApiKey() {
  if (!hasStorage()) return '';
  const result = await chrome.storage.local.get(STORAGE_KEY);
  return result[STORAGE_KEY] || '';
}

export async function saveApiKey(apiKey) {
  if (!hasStorage()) return;
  await chrome.storage.local.set({ [STORAGE_KEY]: apiKey });
}
