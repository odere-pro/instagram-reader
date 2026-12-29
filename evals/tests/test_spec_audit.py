import json
from pathlib import Path

import pytest

from evals.spec_audit import audit, main

pytestmark = pytest.mark.req("RS-36")

TABLE = {"kind": "table", "title": "Tools", "rows": [["Pruning"], ["Grafting"]]}
RANKING = {"kind": "tier_list", "title": "Trees", "tiers": [{"tier": "S", "item": "Alder"}]}
PICTURE = {"kind": "picture", "title": "A page"}
UNKNOWN = "The evidence does not hold the name 'Elm' of the infographic 'Trees'"


def write(folder: Path, name: str, drawings: dict[int, dict | None], findings=()) -> None:
    visuals = [{"frame": frame, "image": "", "drawing": made} for frame, made in drawings.items()]
    spec = {"visuals": visuals, "findings": list(findings)}
    (folder / f"{name}.json").write_text(json.dumps(spec))


def test_a_spec_with_good_drawings_has_nothing_to_check(tmp_path: Path):
    write(tmp_path, "REELA", {3: TABLE, 9: PICTURE})
    (tmp_path / "schema.json").write_text("{}")
    assert audit(tmp_path) == [
        "1 specs, 0 frames to check by eye in 0 specs",
        "REELA: 1 drawings, 1 pictures, 0 to check",
    ]


def test_a_frame_with_no_drawing_is_named(tmp_path: Path):
    write(tmp_path, "REELA", {3: TABLE, 60: None})
    assert audit(tmp_path)[2] == "  frame 60: no drawing, the screenshot only"


def test_each_ranking_of_a_spec_with_two_rankings_is_named(tmp_path: Path):
    write(tmp_path, "REELA", {51: RANKING, 57: RANKING})
    assert audit(tmp_path)[2:] == [
        "  frame 51: one of 2 rankings",
        "  frame 57: one of 2 rankings",
    ]


def test_a_name_that_the_evidence_does_not_hold_is_named(tmp_path: Path):
    write(tmp_path, "REELA", {57: RANKING}, [UNKNOWN, "Dropped fact 'a' = 'b'"])
    assert audit(tmp_path)[2:] == [f"  {UNKNOWN}"]


def test_the_first_line_counts_the_frames_and_the_specs(tmp_path: Path):
    write(tmp_path, "REELA", {3: None, 4: None})
    write(tmp_path, "REELB", {3: TABLE})
    assert audit(tmp_path)[0] == "2 specs, 2 frames to check by eye in 1 specs"


def test_the_command_prints_the_report(tmp_path: Path, capsys):
    write(tmp_path, "REELA", {3: None})
    assert main(["--specs", str(tmp_path)]) == 0
    assert "frame 3: no drawing" in capsys.readouterr().out
