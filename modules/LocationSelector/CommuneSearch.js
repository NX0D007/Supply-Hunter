// ===== CHAMP "VILLE / COMMUNE" =====
// Propose les villes pendant la saisie. Entrée ajoute la première proposition.

import { state } from './LocationManager.js';
import { searchCommunes, toKnownCommune } from '../../data/communes/index.js';

export function initCommuneSearch(input, list, onChange) {
  const hideList = () => {
    list.style.display = 'none';
  };

  const add = (commune) => {
    state.selectedLocations.add(commune);
    onChange();
    input.value = '';
    // "input" ferme la liste et sauvegarde le formulaire (voir domUtils.js)
    input.dispatchEvent(new Event('input', { bubbles: true }));
  };

  const addItem = (commune, label, detail) => {
    const item = document.createElement('label');
    item.className = 'region-item';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.addEventListener('change', () => {
      add(commune);
      input.focus();
    });
    item.append(checkbox, label);
    if (detail) {
      const small = document.createElement('span');
      small.className = 'item-detail';
      small.textContent = detail;
      item.append(small);
    }
    list.appendChild(item);
  };

  const showSuggestions = async () => {
    const text = input.value.trim();
    const country = state.currentCountry;
    if (!text) {
      hideList();
      return;
    }
    const communes = await searchCommunes(country, text, state.selectedLocations);
    // Le texte ou le pays a changé pendant la lecture de la liste
    if (text !== input.value.trim() || country !== state.currentCountry) return;

    list.innerHTML = '';
    communes.forEach(({ label, otherName }) => addItem(label, label, otherName));
    if (communes.length === 0) addItem(text, `Ajouter « ${text} »`);
    list.style.display = 'block';
  };

  // Ajoute le texte encore dans le champ (ville tapée sans choisir de proposition)
  const addTypedCommune = async () => {
    const text = input.value.trim();
    if (text) add(await toKnownCommune(state.currentCountry, text));
  };

  input.addEventListener('input', showSuggestions);
  input.addEventListener('focus', showSuggestions);
  input.addEventListener('keydown', async (e) => {
    if (e.key === 'Escape') hideList();
    if (e.key !== 'Enter' || e.isComposing || !input.value.trim()) return;
    e.preventDefault();
    const text = input.value.trim();
    const [first] = await searchCommunes(state.currentCountry, text, state.selectedLocations);
    if (text === input.value.trim()) add(first ? first.label : text);
  });
  document.addEventListener('click', (e) => {
    if (!list.contains(e.target) && !input.contains(e.target)) hideList();
  });

  return { addTypedCommune };
}
