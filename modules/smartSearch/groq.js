// ===== APPEL À GROQ =====
// Envoie une demande à l'IA et renvoie sa réponse, toujours dans la forme demandée.
// Doc : https://console.groq.com/docs/structured-outputs

const API_URL = 'https://api.groq.com/openai/v1/chat/completions';
export const MODEL = 'openai/gpt-oss-20b';
const TIMEOUT_MS = 20000;

// Erreur dont le message peut être montré à l'utilisateur
export class AiError extends Error {
  constructor(message, { isKeyProblem = false } = {}) {
    super(message);
    this.isKeyProblem = isKeyProblem;
  }
}

function errorForStatus(status) {
  if (status === 401) {
    return new AiError('Clé Groq refusée. Vérifiez-la ou créez-en une nouvelle.', { isKeyProblem: true });
  }
  if (status === 429) {
    return new AiError('Limite gratuite de Groq atteinte. Réessayez plus tard.');
  }
  return new AiError('L\'IA n\'a pas pu répondre. Réessayez, ou remplissez le formulaire vous-même.');
}

// examples = [[question, réponse attendue], ...]
export async function askGroq({ system, examples, question, schemaName, schema }, apiKey) {
  let response;
  try {
    response = await fetch(API_URL, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${apiKey}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        model: MODEL,
        messages: [
          { role: 'system', content: system },
          ...examples.flatMap(([text, answer]) => [
            { role: 'user', content: text },
            { role: 'assistant', content: JSON.stringify(answer) }
          ]),
          { role: 'user', content: question }
        ],
        temperature: 0,
        reasoning_effort: 'low', // une extraction simple : la vitesse d'abord
        include_reasoning: false,
        response_format: {
          type: 'json_schema',
          json_schema: { name: schemaName, strict: true, schema }
        }
      }),
      signal: AbortSignal.timeout(TIMEOUT_MS)
    });
  } catch (e) {
    console.error(e);
    throw new AiError('Impossible de joindre l\'IA. Vérifiez votre connexion internet.');
  }

  if (!response.ok) {
    console.error('Groq', response.status, await response.text());
    throw errorForStatus(response.status);
  }

  try {
    const data = await response.json();
    return JSON.parse(data.choices[0].message.content);
  } catch (e) {
    console.error(e);
    throw errorForStatus(response.status);
  }
}
