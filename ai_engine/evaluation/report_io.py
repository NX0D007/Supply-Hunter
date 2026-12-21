import json
from pathlib import Path
from typing import Any


EVALUATION_DIRECTORY = Path(__file__).resolve().parent
PROTECTED_REPORT_PATHS = {
    (EVALUATION_DIRECTORY / "results" / "baseline_results.json").resolve(),
    (EVALUATION_DIRECTORY / "v2" / "results" / "baseline_results.json").resolve(),
    (EVALUATION_DIRECTORY / "v3" / "results" / "retrieval_comparison.json").resolve(),
    (EVALUATION_DIRECTORY / "v4" / "results" / "quality_validation.json").resolve(),
    (EVALUATION_DIRECTORY / "v5" / "results" / "human_validation.json").resolve(),
}


def write_json_report_create_only(path: Path, report: dict[str, Any]) -> Path:
    output_path = path.resolve()
    if output_path in PROTECTED_REPORT_PATHS:
        raise ValueError(f"Refusing to write a frozen historical report: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8", newline="\n") as report_file:
        report_file.write(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    return output_path
