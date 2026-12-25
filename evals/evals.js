// ===== TEST DE L'IA =====
// Envoie chaque phrase à l'IA et compte les formulaires bien remplis.
// Deux tests : la recherche intelligente (cases.js) et les demandes de suivi (followUpCases.js).

import searchCases from './cases.js';
import followUpCases from './followUpCases.js';
import { FIELDS, scoreCase, scoreFollowUp } from './score.js';
import { extractCriteria } from '../modules/smartSearch/aiClient.js';
import { extractChanges } from '../modules/followUp/changesClient.js';
import { MODEL } from '../modules/smartSearch/groq.js';
import { loadApiKey } from '../modules/storage/apiKey.js';

// Le plan gratuit limite le nombre de demandes et de mots par minute
const DELAY_MS = 9000;
const MAX_ERRORS_IN_A_ROW = 2;

// ask = appel à l'IA, score = notation de sa réponse, describe = texte affiché dans le détail
const SUITES = [
  {
    button: document.getElementById('runSearchBtn'),
    name: 'Recherche intelligente',
    cases: searchCases,
    ask: ({ text }, apiKey) => extractCriteria(text, apiKey),
    score: scoreCase,
    describe: ({ text }) => text
  },
  {
    button: document.getElementById('runFollowUpBtn'),
    name: 'Demandes de suivi',
    cases: followUpCases,
    ask: ({ from, text }, apiKey) => extractChanges(from, text, apiKey),
    score: scoreFollowUp,
    describe: ({ from, text }) => `${from.product}, ${from.selectedLocations.join(', ') || from.country} : « ${text} »`
  }
];

const status = document.getElementById('evalStatus');
const report = document.getElementById('evalReport');
const scoresTable = document.getElementById('evalScores');
const detailsTable = document.getElementById('evalDetails');
const copyBtn = document.getElementById('copyReportBtn');
let markdown = '';

const wait = (ms) => new Promise(resolve => setTimeout(resolve, ms));
const percent = ({ correct, total }) => total ? `${Math.round(100 * correct / total)} % (${correct}/${total})` : '-';
const count = (values) => ({ correct: values.filter(Boolean).length, total: values.length });

function addRow(table, cells, tag = 'td') {
  const row = table.insertRow();
  cells.forEach(({ text, isWrong }) => {
    const cell = document.createElement(tag);
    cell.textContent = text;
    cell.classList.toggle('eval-wrong', Boolean(isWrong));
    row.appendChild(cell);
  });
}

const show = (value) => Array.isArray(value) ? value.join(', ') || 'tout le pays' : value;

// Texte des champs faux : "Lieux : Lyon au lieu de Rhône (69)"
function describeErrors({ fields, isCorrect, expected, result, refusal }) {
  if (isCorrect) return 'OK';
  if (!expected) return `Aurait dû être refusée. Produit trouvé : ${result.product}`;
  if (refusal) return `Refusée à tort : ${refusal}`;
  return Object.keys(fields)
    .filter(name => !fields[name])
    .map(name => {
      const wanted = name === 'product' ? expected.product[0] : show(expected[name]);
      return `${FIELDS[name]} : ${show(result[name])} au lieu de ${wanted}`;
    })
    .join(' ; ');
}

function showReport({ name, cases, describe }, scored, medianSeconds) {
  const filled = scored.filter(({ score }) => score.expected);
  const rows = [
    ['Demandes entièrement correctes', count(scored.map(({ score }) => score.isCorrect))],
    ['dont phrases de contrôle', count(scored.filter(({ testCase }) => testCase.isControl).map(({ score }) => score.isCorrect))],
    ...Object.entries(FIELDS).map(([name, label]) => [label, count(filled.map(({ score }) => score.fields[name]))]),
    ['Demandes à refuser', count(scored.filter(({ score }) => !score.expected).map(({ score }) => score.isCorrect))]
  ];

  scoresTable.innerHTML = '';
  rows.forEach(([label, score]) => addRow(scoresTable, [{ text: label }, { text: percent(score) }]));
  addRow(scoresTable, [{ text: 'Temps de réponse médian' }, { text: `${medianSeconds} s` }]);

  detailsTable.innerHTML = '';
  addRow(detailsTable, [{ text: 'Phrase' }, { text: 'Produits trouvés' }, { text: 'Résultat' }], 'th');
  scored.forEach(({ testCase, score }) => addRow(detailsTable, [
    { text: describe(testCase) },
    { text: score.result.product || '-' },
    { text: describeErrors(score), isWrong: !score.isCorrect }
  ]));

  markdown = [
    `${name}, modèle ${MODEL}, ${scored.length} phrases sur ${cases.length}, ${new Date().toLocaleDateString('fr-FR')}`,
    '',
    '| Mesure | Résultat |',
    '|---|---|',
    ...rows.map(([label, score]) => `| ${label} | ${percent(score)} |`),
    `| Temps de réponse médian | ${medianSeconds} s |`,
    '',
    ...scored.filter(({ score }) => !score.isCorrect).map(({ testCase, score }) => `- ${describe(testCase)} → ${describeErrors(score)}`)
  ].join('\n');
  report.style.display = 'block';
}

async function run(suite) {
  const { cases, ask, score } = suite;
  const apiKey = await loadApiKey();
  if (!apiKey) {
    status.textContent = '⚠️ Enregistrez d\'abord votre clé Groq dans le panneau SupplyHunter.';
    return;
  }

  SUITES.forEach(({ button }) => { button.disabled = true; });
  report.style.display = 'none';
  const scored = [];
  const times = [];
  const errors = [];
  let errorsInARow = 0;

  for (const [index, testCase] of cases.entries()) {
    status.textContent = `Phrase ${index + 1} sur ${cases.length}... Gardez cet onglet ouvert.`;
    if (index > 0) await wait(DELAY_MS);

    try {
      const startedAt = performance.now();
      const answer = await ask(testCase, apiKey);
      times.push(performance.now() - startedAt);
      scored.push({ testCase, score: score(testCase, answer) });
      errorsInARow = 0;
    } catch (e) {
      // Panne ou limite atteinte : la phrase n'est pas notée
      errors.push(e.message);
      errorsInARow += 1;
      if (e.isKeyProblem || errorsInARow === MAX_ERRORS_IN_A_ROW) break;
    }
  }

  if (scored.length > 0) {
    times.sort((a, b) => a - b);
    showReport(suite, scored, (times[Math.floor(times.length / 2)] / 1000).toFixed(1));
  }
  status.textContent = errors.length === 0
    ? `✅ Test terminé : ${scored.length} phrases notées.`
    : `⚠️ ${scored.length} phrases notées sur ${cases.length}. ${errors.at(-1)}`;
  SUITES.forEach(({ button }) => { button.disabled = false; });
}

document.getElementById('evalIntro').textContent = SUITES
  .map(({ name, cases }) => `${name} : ${cases.length} phrases, environ ${Math.ceil(cases.length * DELAY_MS / 60000)} minutes.`)
  .join(' ') + ' Chaque phrase utilise une de vos demandes gratuites du jour.';
SUITES.forEach(suite => suite.button.addEventListener('click', () => run(suite)));
copyBtn.addEventListener('click', async () => {
  await navigator.clipboard.writeText(markdown);
  copyBtn.textContent = 'Copié ✓';
  setTimeout(() => { copyBtn.textContent = 'Copier le résultat'; }, 1500);
});
