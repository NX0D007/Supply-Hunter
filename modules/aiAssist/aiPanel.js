// ===== BLOC "TERMES DU CATALOGUE" DU PANNEAU (règles du service Python, pas d’IA) =====
// Affiche l'analyse du backend sous le champ Produit.
// Tout le texte venant de l'API passe par textContent (jamais innerHTML).

import {
  AiClientError,
  checkHealth,
  loadApiBase,
  mergeTermsIntoProduct,
  optimizeProduct,
  primaryTerm,
  saveApiBase,
  toViewModel,
} from '../../utils/aiClient.js';

function el(tag, { className, text, attrs } = {}, children = []) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (attrs) Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  children.forEach((child) => child && node.appendChild(child));
  return node;
}

export function setupAiPanel({ productInput }) {
  const enrichBtn = document.getElementById('aiEnrichBtn');
  const languageSelect = document.getElementById('aiLanguage');
  const statusBadge = document.getElementById('aiStatus');
  const resultBox = document.getElementById('aiResult');
  const apiBaseInput = document.getElementById('aiApiBase');
  const saveApiBtn = document.getElementById('aiSaveApiBtn');
  if (!enrichBtn || !resultBox || !productInput) return;

  let apiBase;
  let analyzedProduct = null; // produit auquel correspond le résultat affiché

  const setStatus = (state, text) => {
    statusBadge.dataset.state = state;
    statusBadge.textContent = text;
  };

  const showMessage = (text, tone = 'info') => {
    resultBox.replaceChildren(el('p', { className: `ai-message ai-${tone}`, text }));
    resultBox.hidden = false;
  };

  // Les termes d'un ancien produit ne doivent pas être ajoutés au nouveau.
  const isOutdated = () => analyzedProduct !== null && primaryTerm(productInput.value) !== analyzedProduct;
  productInput.addEventListener('input', () => {
    if (isOutdated()) resultBox.hidden = true;
  });

  const refreshHealth = async () => {
    setStatus('checking', 'Vérification…');
    try {
      const ok = await checkHealth(apiBase, { timeoutMs: 3000 });
      setStatus(ok ? 'online' : 'offline', ok ? 'Connecté' : 'Hors ligne');
    } catch {
      setStatus('offline', 'Hors ligne');
    }
  };

  const render = (view) => {
    const children = [];
    const tone = view.status === 'accepted' ? 'success' : view.status === 'ambiguous' ? 'warning' : 'info';
    children.push(el('p', { className: `ai-message ai-${tone}`, text: view.message }));

    if (view.status === 'accepted') {
      const meta = el('dl', { className: 'ai-meta' });
      const addMeta = (label, value) => {
        if (!value) return;
        meta.append(el('dt', { text: label }), el('dd', { text: value }));
      };
      addMeta('Catégorie', view.category);
      addMeta('Reconnu via', view.matchedTerm ? `« ${view.matchedTerm} »` : null);
      addMeta('Méthode', view.matchTypeLabel);
      addMeta('Saisie', view.inputNote);
      children.push(meta);
      if (view.needsReview) {
        children.push(el('p', {
          className: 'ai-badge-review',
          text: 'Terminologie en attente de relecture par un spécialiste.',
        }));
      }
    }

    if (view.terms.length) {
      const list = el('ul', { className: 'ai-terms' });
      view.terms.forEach((term, index) => {
        const id = `aiTerm${index}`;
        list.appendChild(el('li', {}, [
          el('input', { attrs: { type: 'checkbox', id, value: term.term, checked: '' } }),
          el('label', { attrs: { for: id } }, [
            el('span', { className: 'ai-term-text', text: term.term }),
            el('span', { className: 'ai-lang', text: term.languageLabel, attrs: { title: term.kindLabel } }),
          ]),
        ]));
      });
      const addBtn = el('button', { className: 'ai-add-btn', text: 'Ajouter les termes cochés', attrs: { type: 'button' } });
      addBtn.addEventListener('click', () => {
        const chosen = [...list.querySelectorAll('input:checked')].map((box) => box.value);
        if (!chosen.length) return;
        productInput.value = mergeTermsIntoProduct(productInput.value, chosen);
        // Déclenche la mémoire du formulaire existante.
        productInput.dispatchEvent(new Event('input', { bubbles: true }));
        addBtn.textContent = 'Termes ajoutés ✓';
        addBtn.disabled = true;
      });
      children.push(list, addBtn);
    }

    if (view.status === 'ambiguous' && view.candidates.length) {
      children.push(el('ul', { className: 'ai-candidates' },
        view.candidates.map((candidate) => el('li', { text: `${candidate.name} (${candidate.category})` }))));
    }

    view.warnings.forEach((warning) => children.push(el('p', { className: 'ai-message ai-info', text: warning })));

    if (view.candidates.length) {
      const rows = view.candidates.map((candidate) => el('li', {
        text: `${candidate.name} — ${candidate.matchTypeLabel} — score ${candidate.rankingScore}`,
      }));
      children.push(el('details', { className: 'ai-details' }, [
        el('summary', { text: 'Détails techniques' }),
        el('p', {
          className: 'field-hint',
          text: `Score de classement (heuristique, pas une probabilité). Seuil d’acceptation : ${view.threshold}.`,
        }),
        el('ul', {}, rows),
      ]));
    }

    resultBox.replaceChildren(...children);
    resultBox.hidden = false;
  };

  enrichBtn.addEventListener('click', async () => {
    const product = primaryTerm(productInput.value);
    if (!product) {
      showMessage('Écrivez d’abord un produit à analyser.', 'warning');
      productInput.focus();
      return;
    }
    analyzedProduct = product;
    enrichBtn.disabled = true;
    enrichBtn.textContent = 'Analyse…';
    try {
      const data = await optimizeProduct(apiBase, product, languageSelect.value || null);
      setStatus('online', 'Connecté');
      if (!isOutdated()) render(toViewModel(data));
    } catch (error) {
      if (error instanceof AiClientError && (error.kind === 'network' || error.kind === 'timeout')) {
        setStatus('offline', 'Hors ligne');
      }
      showMessage(error instanceof AiClientError ? error.message : 'Erreur inattendue.', 'error');
      console.error('[SupplyHunter AI]', error);
    } finally {
      enrichBtn.disabled = false;
      enrichBtn.textContent = 'Suggérer des termes';
    }
  });

  saveApiBtn?.addEventListener('click', async () => {
    try {
      apiBase = await saveApiBase(apiBaseInput.value);
      apiBaseInput.value = apiBase;
      await refreshHealth();
    } catch (error) {
      showMessage(error.message, 'error');
    }
  });

  (async () => {
    apiBase = await loadApiBase();
    if (apiBaseInput) apiBaseInput.value = apiBase;
    await refreshHealth();
  })();
}
