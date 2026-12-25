// ===== COMMUNES =====
// Listes trop longues pour un menu : lues seulement quand on cherche une ville.
// Tout est dans l'extension, rien n'est envoyé sur internet.
//
// france.json   : "Lyon (69)", de la plus peuplée à la moins peuplée
// belgique.json : "Gand|Gent" (nom français | nom néerlandais), par ordre alphabétique
// Sources : voir README.md

const FILES = {
  France: 'france.json',
  Belgique: 'belgique.json'
};
const MAX_RESULTS = 20;
const cache = {};

// "St-Étienne" -> "saint etienne"
const toKey = (text) => text
  .normalize('NFD')
  .replace(/[\u0300-\u036f]/g, '')
  .toLowerCase()
  .replace(/œ/g, 'oe')
  .replace(/[^a-z0-9]+/g, ' ')
  .trim()
  .replace(/\bst\b/g, 'saint')
  .replace(/\bste\b/g, 'sainte');

async function readCommunes(country) {
  const response = await fetch(new URL(FILES[country], import.meta.url));
  const lines = await response.json();
  return lines.map(line => {
    const [label, otherName = ''] = line.split('|');
    const names = [label.replace(/ \(\w{2,3}\)$/, ''), otherName].filter(Boolean);
    return { label, otherName, keys: [...names, label].map(toKey) };
  });
}

function loadCommunes(country) {
  if (!cache[country]) {
    cache[country] = readCommunes(country).catch(e => {
      console.error(e);
      delete cache[country];
      return []; // la ville tapée peut toujours être ajoutée telle quelle
    });
  }
  return cache[country];
}

// Villes à proposer : d'abord celles qui commencent par le texte, puis celles qui le contiennent
export async function searchCommunes(country, text, excluded = new Set()) {
  const key = toKey(text);
  if (!key) return [];
  const communes = (await loadCommunes(country)).filter(({ label }) => !excluded.has(label));
  const rank = ({ keys }) => {
    if (keys.includes(key)) return 0;
    if (keys.some(k => k.startsWith(key))) return 1;
    return keys.some(k => k.includes(` ${key}`)) ? 2 : 3;
  };
  return communes
    .map(commune => ({ commune, rank: rank(commune) }))
    .filter(({ rank }) => rank < 3)
    .sort((a, b) => a.rank - b.rank) // tri stable : garde l'ordre de la liste
    .slice(0, MAX_RESULTS)
    .map(({ commune }) => commune);
}

// "lyon" -> "Lyon (69)". Une ville inconnue est gardée telle quelle.
export async function toKnownCommune(country, text) {
  const key = toKey(text);
  const found = (await loadCommunes(country)).find(({ keys }) => keys.includes(key));
  return found ? found.label : text.trim();
}

export async function toKnownCommunes(country, names) {
  return [...new Set(await Promise.all(names.map(name => toKnownCommune(country, name))))];
}
