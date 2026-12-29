import pytest

from evals.case_data import TERM_FORMS, TERM_NAMES, TERMS
from evals.generator import DEFAULT_COUNT, generate_cases
from evals.held_out import held_out_cases

pytestmark = pytest.mark.req("RS-43")

BEFORE = 96
FORMED = generate_cases()[BEFORE:]


def speech_of(case: dict) -> list[str]:
    rows = case["input"]["evidence"].splitlines()
    return [row.split("] ", 1)[1] for row in rows if row.startswith("[ASR")]


def test_the_first_96_cases_do_not_change_when_the_term_cases_are_added():
    assert BEFORE + len(TERM_FORMS) == DEFAULT_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert len({case["id"] for case in generate_cases()}) == DEFAULT_COUNT
    assert {case["split"] for case in FORMED} == {"dev"}


def test_each_term_case_uses_a_new_term_in_a_new_sentence_form_and_gives_no_definition():
    assert len(FORMED) == len(TERM_FORMS) == len(TERM_NAMES) == 3
    assert not set(TERM_NAMES) & set(TERMS)
    for case, form, term in zip(FORMED, TERM_FORMS, TERM_NAMES, strict=True):
        product = case["expected"]["entities"][0]["name"]
        speech = speech_of(case)
        assert case["tags"] == ["term", "tutorial"]
        assert "[LANG] en" in case["input"]["evidence"]
        assert speech == [line.format(product=product, term=term) for line in form[1]]
        assert sum(term in line for line in speech) == 1
        assert "uses" not in speech[0]
        assert case["expected"]["terms"] == [{"term": term, "status": "not_defined"}]
        assert case["expected"]["content_type"] == "explainer"


def test_no_term_and_no_sentence_of_a_term_case_is_in_a_held_out_case():
    held_out = " ".join(case["input"]["evidence"] for case in held_out_cases())
    for term in TERM_NAMES:
        assert term not in held_out
    for case in FORMED:
        assert not [line for line in speech_of(case) if line in held_out]
