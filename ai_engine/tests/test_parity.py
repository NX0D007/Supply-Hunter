import pytest

from evaluation.parity import metrics_match


def test_ignores_float_rounding_between_python_versions() -> None:
    assert metrics_match(
        {"overall": {"precision_at_5": 0.09333333333333334, "count": 15}},
        {"overall": {"precision_at_5": 0.09333333333333332, "count": 15}},
    )


@pytest.mark.parametrize(
    ("actual", "expected"),
    [
        ({"rate": 0.0934}, {"rate": 0.0933}),
        ({"count": 16}, {"count": 15}),
        ({"rate": None}, {"rate": 0.0}),
        ({"rate": 0.5}, {"rate": 0.5, "count": 1}),
        ({"ranks": [1.0]}, {"ranks": [1.0, 2.0]}),
    ],
)
def test_detects_real_differences(actual: dict, expected: dict) -> None:
    assert not metrics_match(actual, expected)
