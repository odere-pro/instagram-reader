import json
from pathlib import Path

import pytest

from tests.module_coverage import main

pytestmark = pytest.mark.req("RS-32")


def report(tmp_path: Path, **shares: float) -> list[str]:
    files = {
        f"src/{name}.py": {"summary": {"percent_covered": share, "num_statements": 10}}
        for name, share in shares.items()
    }
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps({"files": files}), encoding="utf-8")
    return [str(path)]


def test_one_low_module_fails_the_gate(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert main(report(tmp_path, good=100.0, low=89.9)) == 1
    assert "src/low.py: 89.9% of the lines" in capsys.readouterr().out


def test_each_module_at_the_floor_passes(tmp_path: Path) -> None:
    assert main(report(tmp_path, good=100.0, edge=90.0)) == 0


def test_an_empty_report_is_no_pass(tmp_path: Path) -> None:
    assert main(report(tmp_path)) == 1
