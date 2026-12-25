// ===== ONGLET "HISTORIQUE" =====
// Les favoris d'abord, puis les recherches récentes. Un clic remplit le formulaire.

import { addSearch, clearRecent, loadHistory, removeSearch, toggleFavorite } from './historyStore.js';
import { getPlatformLabels } from '../platforms/index.js';
import { showTab } from '../tabs/index.js';

const CLEAR_LABEL = 'Effacer les recherches récentes';
const CONFIRM_MS = 4000;

function formatDate(timestamp) {
  const date = new Date(timestamp);
  const isToday = date.toDateString() === new Date().toDateString();
  return isToday
    ? `Aujourd'hui, ${date.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}`
    : date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
}

function describe({ companyType, precision, country, selectedLocations, platforms, customPlatform }) {
  return [
    precision === 'large' ? 'Tous les fournisseurs' : companyType,
    selectedLocations.join(', ') || country,
    getPlatformLabels(country, platforms, customPlatform).join(', ')
  ];
}

function createElement(tag, className, text = '') {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function createIconButton(className, label) {
  const button = createElement('button', `icon-btn ${className}`);
  button.type = 'button';
  button.title = label;
  button.setAttribute('aria-label', label);
  return button;
}

// fillForm vient de domUtils.js. Renvoie la fonction à appeler après chaque recherche.
export function setupHistory({ fillForm }) {
  const favoriteList = document.getElementById('favoriteList');
  const recentList = document.getElementById('recentList');
  const favoriteTitle = document.getElementById('favoriteTitle');
  const recentTitle = document.getElementById('recentTitle');
  const emptyMessage = document.getElementById('historyEmpty');
  const clearBtn = document.getElementById('clearHistoryBtn');

  const createItem = ({ id, date, form, isFavorite }) => {
    const item = createElement('li', 'history-item');

    const openBtn = createElement('button', 'history-open');
    openBtn.type = 'button';
    openBtn.append(createElement('strong', '', form.product));
    describe(form).forEach(text => openBtn.append(createElement('span', '', text)));
    openBtn.append(createElement('small', '', formatDate(date)));
    openBtn.addEventListener('click', () => {
      fillForm(form);
      showTab('form');
    });

    const favoriteBtn = createIconButton('icon-star', isFavorite ? 'Retirer des favoris' : 'Ajouter aux favoris');
    favoriteBtn.setAttribute('aria-pressed', String(isFavorite));
    favoriteBtn.addEventListener('click', async () => render(await toggleFavorite(id)));

    const removeBtn = createIconButton('icon-trash', 'Supprimer cette recherche');
    removeBtn.addEventListener('click', async () => render(await removeSearch(id)));

    item.append(openBtn, favoriteBtn, removeBtn);
    return item;
  };

  const render = (entries) => {
    const favorites = entries.filter(({ isFavorite }) => isFavorite);
    const recent = entries.filter(({ isFavorite }) => !isFavorite);
    favoriteList.replaceChildren(...favorites.map(createItem));
    recentList.replaceChildren(...recent.map(createItem));
    favoriteTitle.hidden = favorites.length === 0;
    recentTitle.hidden = recent.length === 0;
    clearBtn.hidden = recent.length === 0;
    emptyMessage.hidden = entries.length > 0;
  };

  // Effacer demande un deuxième clic : l'action est définitive
  let confirmTimer = null;
  const stopConfirming = () => {
    clearTimeout(confirmTimer);
    confirmTimer = null;
    clearBtn.textContent = CLEAR_LABEL;
  };
  clearBtn.addEventListener('click', async () => {
    if (confirmTimer) {
      stopConfirming();
      render(await clearRecent());
      return;
    }
    clearBtn.textContent = 'Cliquez encore pour confirmer';
    confirmTimer = setTimeout(stopConfirming, CONFIRM_MS);
  });

  loadHistory().then(render);
  return async (search) => render(await addSearch(search));
}
