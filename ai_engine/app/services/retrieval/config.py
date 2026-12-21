from .models import MatchType


STRATEGY_ORDER: tuple[MatchType, ...] = ("exact", "phrase", "token", "fuzzy")
FUZZY_MIN_TOKEN_LENGTH = 5
FUZZY_MAX_EDIT_DISTANCE = 1
MIN_ACCEPTED_SCORE = 0.80
AMBIGUITY_MARGIN = 0.03
LANGUAGE_PREFERENCE_BONUS = 0.02
PHRASE_SCORE_BASE = 0.90
TOKEN_SCORE_BASE = 0.80
SCORE_COVERAGE_WEIGHT = 0.09


def retrieval_configuration() -> dict[str, object]:
    return {
        "strategy_order": list(STRATEGY_ORDER),
        "fuzzy_min_token_length": FUZZY_MIN_TOKEN_LENGTH,
        "fuzzy_max_edit_distance": FUZZY_MAX_EDIT_DISTANCE,
        "min_accepted_score": MIN_ACCEPTED_SCORE,
        "ambiguity_margin": AMBIGUITY_MARGIN,
        "language_preference_bonus": LANGUAGE_PREFERENCE_BONUS,
        "phrase_score": {
            "base": PHRASE_SCORE_BASE,
            "coverage_weight": SCORE_COVERAGE_WEIGHT,
        },
        "token_score": {
            "base": TOKEN_SCORE_BASE,
            "coverage_weight": SCORE_COVERAGE_WEIGHT,
        },
        "fuzzy_score": "mean normalized Levenshtein similarity per matched label token",
    }
