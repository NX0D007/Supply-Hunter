import json
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx


API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-20b"
NO_MATCH = "none"
MAX_ATTEMPTS = 4

SYSTEM_PROMPT = f"""You match supplier searches to a product catalog. Searches are in French, English or Arabic and may contain typing mistakes.
For each search, choose the candidate product that the buyer wants to purchase, or "{NO_MATCH}".
- A trade name, a variety, a grade or another word for the same product is a match.
- Answer "{NO_MATCH}" if the search is for a different article that only mentions the product: a tool or machine used with it, a container for it, an article made from it, or a plant it comes from.
- Answer "{NO_MATCH}" if no candidate fits. Do not pick the closest one.
- Give exactly one answer for each search number."""


class SelectorError(RuntimeError):
    pass


@dataclass(frozen=True)
class Candidate:
    product_id: str
    name: str


@dataclass(frozen=True)
class Search:
    query: str
    candidates: tuple[Candidate, ...]


# Takes the JSON body of a request, returns the JSON answer written by the model
Send = Callable[[dict], dict]


def groq_sender(api_key: str) -> Send:
    def send(body: dict) -> dict:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = httpx.post(
                    API_URL,
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=body,
                    timeout=60,
                )
            except httpx.HTTPError as error:
                raise SelectorError(f"Groq could not be reached: {error}") from error
            if response.status_code != 429 or attempt == MAX_ATTEMPTS:
                break
            wait = float(response.headers.get("retry-after", 20))
            if wait > 120:
                raise SelectorError(f"Groq limit reached. Try again in {wait / 60:.0f} minutes.")
            time.sleep(wait + 1)
        if response.status_code == 401:
            raise SelectorError("Groq refused the key.")
        if response.is_error:
            raise SelectorError(f"Groq error {response.status_code}: {response.text[:300]}")
        return json.loads(response.json()["choices"][0]["message"]["content"])

    return send


def build_request(searches: list[Search]) -> dict:
    product_ids = sorted({item.product_id for search in searches for item in search.candidates})
    question = [
        {
            "number": number,
            "search": search.query,
            "candidates": {item.product_id: item.name for item in search.candidates},
        }
        for number, search in enumerate(searches, start=1)
    ]
    answer = {
        "type": "object",
        "properties": {
            "number": {"type": "integer"},
            "product_id": {"type": "string", "enum": [*product_ids, NO_MATCH]},
        },
        "required": ["number", "product_id"],
        "additionalProperties": False,
    }
    schema = {
        "type": "object",
        "properties": {"answers": {"type": "array", "items": answer}},
        "required": ["answers"],
        "additionalProperties": False,
    }
    return {
        "model": MODEL,
        "temperature": 0,
        "reasoning_effort": "low",
        "include_reasoning": False,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(question, ensure_ascii=False)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "product_matches", "strict": True, "schema": schema},
        },
    }


def select_products(searches: list[Search], send: Send) -> list[str | None]:
    """One product ID or None per search. The model can only choose a candidate."""
    answers = send(build_request(searches))["answers"]
    chosen = {answer["number"]: answer["product_id"] for answer in answers}
    if len(answers) != len(searches) or set(chosen) != set(range(1, len(searches) + 1)):
        raise SelectorError("The model did not give exactly one answer per search.")

    results: list[str | None] = []
    for number, search in enumerate(searches, start=1):
        allowed = {item.product_id for item in search.candidates}
        results.append(chosen[number] if chosen[number] in allowed else None)
    return results
