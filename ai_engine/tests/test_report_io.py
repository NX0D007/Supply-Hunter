import pytest

from evaluation.report_io import (
    PROTECTED_REPORT_PATHS,
    write_json_report_create_only,
)


@pytest.mark.parametrize("protected_path", sorted(PROTECTED_REPORT_PATHS))
def test_frozen_report_paths_cannot_be_used_as_output(protected_path) -> None:
    with pytest.raises(ValueError, match="frozen historical report"):
        write_json_report_create_only(protected_path, {"status": "new"})


def test_report_output_is_create_only(tmp_path) -> None:
    output = tmp_path / "new-report.json"
    write_json_report_create_only(output, {"status": "first"})

    with pytest.raises(FileExistsError):
        write_json_report_create_only(output, {"status": "overwrite"})

    assert output.read_text(encoding="utf-8") == '{\n  "status": "first"\n}\n'
