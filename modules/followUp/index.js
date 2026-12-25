// ===== DEMANDES DE SUIVI =====
// Après une recherche : "plutôt en Bretagne" -> l'IA change ce champ -> nouvelle recherche.

import { extractChanges } from './changesClient.js';
import { applyChanges } from './applyChanges.js';
import { toKnownCommunes } from '../../data/communes/index.js';
import { loadApiKey } from '../storage/apiKey.js';

// getForm / fillForm / generate viennent de domUtils.js
export function setupFollowUp({ getForm, fillForm, generate }) {
  const input = document.getElementById('followUpInput');
  const button = document.getElementById('followUpBtn');
  const status = document.getElementById('followUpStatus');

  const showStatus = (message, type = '') => {
    status.textContent = message;
    status.classList.toggle('is-error', type === 'error');
    status.classList.toggle('is-success', type === 'success');
  };

  const send = async () => {
    const request = input.value.trim();
    if (button.disabled) return;
    if (!request) {
      showStatus('Écrivez d\'abord ce que vous voulez changer.', 'error');
      input.focus();
      return;
    }
    const apiKey = await loadApiKey();
    if (!apiKey) {
      showStatus('Ajoutez d\'abord votre clé Groq gratuite : bouton clé, en haut du panneau.', 'error');
      return;
    }

    button.disabled = true;
    showStatus('Modification en cours...');
    try {
      const current = getForm();
      const { form, changed, ignored } = applyChanges(await extractChanges(current, request, apiKey), request, current);
      if (form.locationType === 'commune') {
        form.selectedLocations = await toKnownCommunes(form.country, form.selectedLocations);
      }
      fillForm(form);
      await generate();

      input.value = '';
      const messages = [`Modifié : ${changed.join(', ')}.`];
      if (ignored.length > 0) messages.push(`Non repris : ${ignored.join(', ')}.`);
      showStatus(messages.join(' '), 'success');
    } catch (e) {
      showStatus(e.message, 'error');
    } finally {
      button.disabled = false;
    }
  };

  button.addEventListener('click', send);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing) {
      e.preventDefault();
      send();
    }
  });

  // Le message ne concerne plus une recherche relancée à la main
  return { clearStatus: () => showStatus('') };
}
