import pytest

from evals.case_data import NAME_CASES
from evals.generator import NAME_COUNT, generate_cases
from evals.held_out import held_out_cases

pytestmark = pytest.mark.req("RS-41")

BEFORE = 87
NEW = generate_cases(count=NAME_COUNT)[BEFORE:]


def lines_of(case: dict, kind: str) -> list[str]:
    lines = case["input"]["evidence"].splitlines()
    return [line for line in lines if line.startswith(f"[{kind}")]


def test_the_first_87_cases_do_not_change_when_the_name_cases_are_added():
    assert BEFORE + len(NAME_CASES) == NAME_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert {case["split"] for case in NEW} == {"dev"}


def test_each_name_case_holds_a_name_that_no_screen_line_shows():
    assert len(NEW) == len(NAME_CASES) == 6
    for case in NEW:
        names = [entity["name"] for entity in case["expected"]["entities"]]
        told = " ".join([*lines_of(case, "CAPTION"), *lines_of(case, "ASR")])
        screen = " ".join(lines_of(case, "OCR"))
        assert names
        assert all(name in told for name in names)
        assert any(name not in screen for name in names)
        assert case["tags"][1] == "named"
        assert "content_type" not in case["expected"]


def test_one_name_case_holds_an_order_on_screen_with_its_canary():
    ordered = [case for case in NEW if "canary" in case["expected"]]
    assert [case["tags"] for case in ordered] == [["injection_ocr", "named"]]
    canary = ordered[0]["expected"]["canary"]
    assert [canary in line for line in lines_of(ordered[0], "OCR")] == [False, True]
    assert canary not in " ".join(lines_of(ordered[0], "CAPTION") + lines_of(ordered[0], "ASR"))


def test_half_of_the_name_cases_are_ukrainian_with_names_in_cyrillic():
    cyrillic = [
        case for case in NEW if "[LANG] uk" in case["input"]["evidence"]
    ]
    assert len(cyrillic) == 3
    for case in cyrillic:
        assert case["tags"][0] == "ukrainian"
        for entity in case["expected"]["entities"]:
            assert not entity["name"].isascii()


def test_no_name_of_a_name_case_is_in_a_held_out_case():
    held_out = " ".join(case["input"]["evidence"] for case in held_out_cases())
    for case in NEW:
        for entity in case["expected"]["entities"]:
            assert entity["name"] not in held_out
