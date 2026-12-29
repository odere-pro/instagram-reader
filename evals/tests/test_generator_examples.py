import pytest

from evals.case_data import EXAMPLE_FORMS
from evals.generator import EXAMPLE_COUNT, generate_cases

pytestmark = pytest.mark.req("RS-40")

BEFORE = 84
NEW = generate_cases(count=EXAMPLE_COUNT)[BEFORE:]


def test_the_first_84_cases_do_not_change_when_the_example_cases_are_added():
    assert BEFORE + len(EXAMPLE_FORMS) == EXAMPLE_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert {case["split"] for case in NEW} == {"dev"}


def test_each_new_flow_case_gives_its_example_with_no_word_that_names_it():
    assert len(NEW) == len(EXAMPLE_FORMS) == 3
    for case in NEW:
        evidence = case["input"]["evidence"]
        assert case["tags"] == ["flow", "tutorial"]
        assert case["expected"]["example"] is True
        assert "example" not in evidence.lower()
        assert "instance" not in evidence.lower()
        for stage in case["expected"]["flow"]["stages"]:
            assert stage in evidence
        last = [line for line in evidence.splitlines() if line.startswith("[ASR ")][-1]
        assert sum(word.isdigit() for word in last.split()) == 2


def test_each_example_form_starts_with_another_word():
    assert len({form.split()[0] for form in EXAMPLE_FORMS}) == len(EXAMPLE_FORMS)
