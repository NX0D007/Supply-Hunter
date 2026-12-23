// ===== SITES =====
// Cases à cocher : une recherche peut couvrir plusieurs sites à la fois.

import { getCountryData } from '../../data/countries/index.js';

export const CUSTOM = 'custom';

// Affiche les sites du pays, le premier est coché
export function renderPlatforms(container, country) {
  container.innerHTML = '';
  getCountryData(country).platforms.forEach(({ value, label }, index) => {
    const chip = document.createElement('label');
    chip.className = 'chip';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.value = value;
    checkbox.checked = index === 0;
    chip.append(checkbox, label);
    container.appendChild(chip);
  });
}

const getCheckboxes = (container) => Array.from(container.querySelectorAll('input'));

export function getPlatforms(container) {
  return getCheckboxes(container).filter(box => box.checked).map(box => box.value);
}

// Ignore les sites qui n'existent pas (plus) pour ce pays
export function setPlatforms(container, values) {
  const boxes = getCheckboxes(container);
  if (!boxes.some(box => values.includes(box.value))) return;
  boxes.forEach(box => {
    box.checked = values.includes(box.value);
  });
}

// Noms à afficher : ['societe.com', 'custom'] -> ['Societe.com', 'alibaba.com']
export function getPlatformLabels(country, values, customPlatform) {
  return getCountryData(country).platforms
    .filter(({ value }) => values.includes(value))
    .map(({ value, label }) => value === CUSTOM ? customPlatform : label.replace(/ \(.*$/, ''));
}
