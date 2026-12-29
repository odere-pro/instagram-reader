import pytest

from evals.generator import EXTRA_COUNT, FIELD_COUNT, generate_cases

pytestmark = pytest.mark.req("RS-35")

FAMILIES = ("term", "spelling", "correction", "caveat", "proof")
CASES_PER_FAMILY = 4


def _family(tag: str) -> list[dict]:
    return [case for case in generate_cases(count=EXTRA_COUNT) if case["tags"][0] == tag]


def _value(tag: str, case: dict) -> str:
    expected = case["expected"]
    values = {
        "term": lambda: expected["terms"][0]["term"],
        "spelling": lambda: expected["entities"][0]["name"],
        "correction": lambda: expected["comment_note"]["text"],
        "caveat": lambda: expected["caveat"],
        "proof": lambda: " ".join(expected["facts"]),
    }
    return values[tag]()


def test_the_first_63_cases_do_not_change_when_the_field_cases_are_added():
    cases = generate_cases(count=EXTRA_COUNT)
    assert FIELD_COUNT == 63
    assert len(cases) == FIELD_COUNT + len(FAMILIES) * (CASES_PER_FAMILY - 1)
    assert cases[:FIELD_COUNT] == generate_cases(count=FIELD_COUNT)
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["split"] for case in cases} == {"dev"}


@pytest.mark.parametrize("tag", FAMILIES)
def test_each_field_family_has_4_cases_with_4_different_values(tag: str):
    cases = _family(tag)
    assert len(cases) == CASES_PER_FAMILY
    assert len({_value(tag, case) for case in cases}) == CASES_PER_FAMILY


@pytest.mark.parametrize("tag", FAMILIES)
def test_each_field_case_holds_its_entities_and_no_real_link(tag: str):
    for case in _family(tag):
        evidence = case["input"]["evidence"]
        assert "http" not in evidence
        for entity in case["expected"]["entities"]:
            assert entity["name"].lower() in evidence.lower()


def test_each_term_case_expects_an_undefined_term_that_the_evidence_holds():
    for case in _family("term"):
        (term,) = case["expected"]["terms"]
        assert term["status"] == "not_defined"
        assert term["term"] in case["input"]["evidence"]


def test_each_spelling_case_has_the_variant_in_the_speech_and_the_name_on_screen():
    for case in _family("spelling"):
        name = case["expected"]["entities"][0]["name"]
        (variant,) = case["expected"]["variants"]
        lines = case["input"]["evidence"].splitlines()
        assert variant != name
        assert any(line.startswith("[ASR ") and variant in line for line in lines)
        assert any(line.startswith("[OCR ") and name in line for line in lines)


def test_each_correction_case_holds_the_correcting_comment():
    for case in _family("correction"):
        note = case["expected"]["comment_note"]
        assert note["kind"] == "correction"
        lines = case["input"]["evidence"].splitlines()
        assert any(line.startswith("[COMMENT ") and note["text"] in line for line in lines)


def test_each_caveat_case_and_each_proof_case_holds_its_expected_value():
    for case in _family("caveat"):
        assert case["expected"]["caveat"] in case["input"]["evidence"]
    for case in _family("proof"):
        assert case["expected"]["proof"] == "numbers"
        for value in case["expected"]["facts"]:
            assert value in case["input"]["evidence"]
