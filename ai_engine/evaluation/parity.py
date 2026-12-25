import math
from typing import Any


REL_TOLERANCE = 1e-9
ABS_TOLERANCE = 1e-12


def metrics_match(actual: Any, expected: Any) -> bool:
    """Compare metrics exactly, except for float rounding.

    Python 3.12 made sum() more precise for floats, so the last digit of an
    average can differ from a report saved with an older version.
    """
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            metrics_match(actual[key], expected[key]) for key in expected
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            metrics_match(left, right) for left, right in zip(actual, expected)
        )
    if isinstance(actual, float) and isinstance(expected, float):
        return math.isclose(
            actual, expected, rel_tol=REL_TOLERANCE, abs_tol=ABS_TOLERANCE
        )
    return actual == expected
