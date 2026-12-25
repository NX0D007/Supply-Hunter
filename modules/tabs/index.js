// ===== ONGLETS =====
// "Décrire" (recherche intelligente), "Formulaire" et "Historique".
// Le dernier onglet utilisé est rouvert la fois suivante.

const STORAGE_KEY = 'supplyhunter_tab';
const NAMES = ['describe', 'form', 'history'];

const getTab = (name) => document.getElementById(`tab-${name}`);
const getPanel = (name) => document.getElementById(`panel-${name}`);

export function showTab(name) {
  NAMES.forEach(other => {
    const isActive = other === name;
    getTab(other).setAttribute('aria-selected', String(isActive));
    getTab(other).tabIndex = isActive ? 0 : -1;
    getPanel(other).hidden = !isActive;
  });
  document.getElementById('supplyhunter-popup').scrollTop = 0;
  localStorage.setItem(STORAGE_KEY, name);
}

export function isTabOpen(name) {
  return !getPanel(name).hidden;
}

export function setupTabs() {
  NAMES.forEach((name, index) => {
    getTab(name).addEventListener('click', () => showTab(name));
    // Flèches gauche / droite pour changer d'onglet au clavier
    getTab(name).addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      e.preventDefault();
      const step = e.key === 'ArrowRight' ? 1 : -1;
      const next = NAMES[(index + step + NAMES.length) % NAMES.length];
      showTab(next);
      getTab(next).focus();
    });
  });

  const saved = localStorage.getItem(STORAGE_KEY);
  if (NAMES.includes(saved)) showTab(saved);
}
