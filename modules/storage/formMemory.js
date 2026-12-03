// ===== MÉMOIRE DU FORMULAIRE =====
// Garde la dernière recherche dans chrome.storage.local
// -> à la réouverture du popup, le formulaire est déjà rempli.
// Ce module ne touche pas au DOM : il lit / écrit un simple objet.
// (c'est domUtils.js qui remplit les champs)

const STORAGE_KEY = 'supplyhunter_lastSearch';

// chrome.storage n'existe que dans l'extension
// (pas si on ouvre popup.html directement dans le navigateur)
function hasStorage() {
  return typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local;
}

// LIRE la dernière recherche (null si rien de sauvegardé)
export async function loadForm() {
  if (!hasStorage()) return null;
  const result = await chrome.storage.local.get(STORAGE_KEY);
  return result[STORAGE_KEY] || null;
}

// SAUVEGARDER l'état actuel du formulaire
export async function saveForm(data) {
  if (!hasStorage()) return;
  await chrome.storage.local.set({ [STORAGE_KEY]: data });
}

// EFFACER la mémoire (bouton Réinitialiser)
export async function clearForm() {
  if (!hasStorage()) return;
  await chrome.storage.local.remove(STORAGE_KEY);
}
