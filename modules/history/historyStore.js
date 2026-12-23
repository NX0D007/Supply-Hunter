// ===== HISTORIQUE : STOCKAGE =====
// Garde les recherches dans chrome.storage.local, sur l'ordinateur de l'utilisateur.
// Une recherche : { id, date, query, form, isFavorite }

const STORAGE_KEY = 'supplyhunter_history';
const MAX_RECENT = 50; // les favoris ne comptent pas

// chrome.storage n'existe que dans l'extension (voir formMemory.js)
function hasStorage() {
  return typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local;
}

// De la plus récente à la plus ancienne
export async function loadHistory() {
  if (!hasStorage()) return [];
  const result = await chrome.storage.local.get(STORAGE_KEY);
  return result[STORAGE_KEY] || [];
}

async function save(entries) {
  if (hasStorage()) await chrome.storage.local.set({ [STORAGE_KEY]: entries });
  return entries;
}

// La même recherche refaite remonte en haut de la liste, sans doublon
export async function addSearch({ query, form }) {
  const entries = await loadHistory();
  const previous = entries.find(entry => entry.query === query);
  const entry = {
    id: previous ? previous.id : crypto.randomUUID(),
    date: Date.now(),
    query,
    form,
    isFavorite: Boolean(previous && previous.isFavorite)
  };

  let recentCount = 0;
  return save([entry, ...entries.filter(other => other !== previous)].filter(({ isFavorite }) => {
    if (isFavorite) return true;
    recentCount += 1;
    return recentCount <= MAX_RECENT;
  }));
}

export async function toggleFavorite(id) {
  const entries = await loadHistory();
  return save(entries.map(entry => entry.id === id ? { ...entry, isFavorite: !entry.isFavorite } : entry));
}

export async function removeSearch(id) {
  const entries = await loadHistory();
  return save(entries.filter(entry => entry.id !== id));
}

// Efface tout sauf les favoris
export async function clearRecent() {
  const entries = await loadHistory();
  return save(entries.filter(({ isFavorite }) => isFavorite));
}
