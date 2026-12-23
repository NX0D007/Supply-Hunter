// ===== RECHERCHE INTELLIGENTE =====
// L'utilisateur décrit son besoin -> l'IA remplit le formulaire -> il vérifie et génère.

import { extractCriteria } from './aiClient.js';
import { resolveSearch } from './resolveSearch.js';
import { showTab, isTabOpen } from '../tabs/index.js';
import { toKnownCommune } from '../../data/communes/index.js';
import { loadApiKey, saveApiKey } from '../storage/apiKey.js';

const BUTTON_LABEL = 'Remplir le formulaire';

// getForm / fillForm viennent de domUtils.js, qui gère les champs
export async function setupSmartSearch({ getForm, fillForm }) {
  const input = document.getElementById('smartInput');
  const button = document.getElementById('smartBtn');
  const status = document.getElementById('smartStatus');
  const formNotice = document.getElementById('formNotice');
  const keyPanel = document.getElementById('keyPanel');
  const keyInput = document.getElementById('keyInput');
  const saveKeyBtn = document.getElementById('saveKeyBtn');
  const changeKeyBtn = document.getElementById('changeKeyBtn');

  let apiKey = await loadApiKey();

  const showStatus = (message, isError = false) => {
    status.textContent = message;
    status.classList.toggle('is-error', isError);
  };

  // Sans clé : on montre le champ pour l'ajouter. Avec clé : le bouton clé de l'en-tête l'ouvre.
  const showKeyPanel = (isOpen) => {
    keyPanel.style.display = isOpen ? 'block' : 'none';
    changeKeyBtn.setAttribute('aria-expanded', String(isOpen));
  };

  const saveKey = async () => {
    const key = keyInput.value.trim();
    if (!key) {
      showStatus('Collez d\'abord votre clé Groq.', true);
      keyInput.focus();
      return;
    }
    await saveApiKey(key);
    apiKey = key;
    keyInput.value = '';
    showKeyPanel(false);
    showStatus('Clé enregistrée. Décrivez votre besoin.');
    input.focus();
  };

  const fillFromDescription = async () => {
    const description = input.value.trim();
    if (button.disabled) return;
    if (!description) {
      showStatus('Décrivez d\'abord ce que vous cherchez.', true);
      input.focus();
      return;
    }
    if (!apiKey) {
      showKeyPanel(true);
      showStatus('Ajoutez d\'abord votre clé Groq gratuite.', true);
      keyInput.focus();
      return;
    }

    button.disabled = true;
    formNotice.textContent = '';
    button.textContent = 'Un instant...';
    showStatus('Analyse de votre demande...');

    try {
      const criteria = await extractCriteria(description, apiKey);
      const { form, ignored, anyCompanyType } = resolveSearch(criteria, description, getForm());
      if (form.locationType === 'commune') {
        // "lyon" -> "Lyon (69)"
        const communes = form.selectedLocations.map(name => toKnownCommune(form.country, name));
        form.selectedLocations = [...new Set(await Promise.all(communes))];
      }
      fillForm(form);

      const messages = ['Formulaire rempli. Vérifiez-le, puis générez la recherche.'];
      if (anyCompanyType) messages.push('Aucun type de fournisseur indiqué : tous sont inclus.');
      if (ignored.length > 0) messages.push(`Non repris : ${ignored.join(', ')}.`);
      // La suite se passe dans l'autre onglet : le message s'affiche là-bas
      showStatus('');
      showKeyPanel(false);
      showTab('form');
      formNotice.textContent = messages.join(' ');
      formNotice.classList.add('is-success');
    } catch (e) {
      showStatus(e.message, true);
      if (e.isKeyProblem) showKeyPanel(true);
    } finally {
      button.disabled = false;
      button.textContent = BUTTON_LABEL;
    }
  };

  showKeyPanel(!apiKey);
  button.addEventListener('click', fillFromDescription);
  saveKeyBtn.addEventListener('click', saveKey);
  changeKeyBtn.addEventListener('click', () => {
    const isOpen = isTabOpen('describe') && keyPanel.style.display === 'block';
    showTab('describe');
    showKeyPanel(!isOpen);
    if (!isOpen) keyInput.focus();
  });
  document.querySelectorAll('.example').forEach(example => {
    example.addEventListener('click', () => {
      input.value = example.textContent;
      input.focus();
    });
  });
  keyInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') saveKey();
  });
  // Entrée = lancer, Maj + Entrée = nouvelle ligne
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      fillFromDescription();
    }
  });
}
