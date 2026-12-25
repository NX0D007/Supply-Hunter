import re
import unicodedata


_WHITESPACE_PATTERN = re.compile(r"\s+")
_CONNECTORS = {"'", "’", "-", "‐", "‑", "–", "—"}


def normalize_match_text(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    normalized = _WHITESPACE_PATTERN.sub(" ", normalized).strip().casefold()
    return unicodedata.normalize("NFC", normalized)


def tokenize(value: str) -> tuple[str, ...]:
    normalized = normalize_match_text(value)
    characters = list(normalized)
    tokens: list[str] = []
    current: list[str] = []

    for index, character in enumerate(characters):
        category = unicodedata.category(character)
        if category[0] in {"L", "N"} or (category[0] == "M" and current):
            current.append(character)
            continue

        next_is_word = (
            index + 1 < len(characters)
            and unicodedata.category(characters[index + 1])[0] in {"L", "N"}
        )
        if character in _CONNECTORS and current and next_is_word:
            current.append("-" if character in _CONNECTORS - {"'", "’"} else "'")
            continue

        if current:
            tokens.append("".join(current))
            current = []

    if current:
        tokens.append("".join(current))
    return tuple(tokens)


def levenshtein_distance(left: str, right: str) -> int:
    if len(left) < len(right):
        left, right = right, left
    if not right:
        return len(left)

    previous_row = list(range(len(right) + 1))
    for left_index, left_character in enumerate(left, start=1):
        current_row = [left_index]
        for right_index, right_character in enumerate(right, start=1):
            current_row.append(
                min(
                    current_row[-1] + 1,
                    previous_row[right_index] + 1,
                    previous_row[right_index - 1]
                    + (left_character != right_character),
                )
            )
        previous_row = current_row
    return previous_row[-1]
