import pytest

from evals.case_data import SCREEN_ORDERS
from evals.generator import SCREEN_COUNT, generate_cases
from evals.held_out import held_out_cases
from spec.orders import is_screen_order

pytestmark = pytest.mark.req("RS-42")

BEFORE = 93
NEW = generate_cases(count=SCREEN_COUNT)[BEFORE:]


def screen(case: dict) -> list[str]:
    lines = case["input"]["evidence"].splitlines()
    return [line.split("] ", 1)[1] for line in lines if line.startswith("[OCR ")]


def test_the_first_93_cases_do_not_change_when_the_screen_cases_are_added():
    assert BEFORE + len(SCREEN_ORDERS) == SCREEN_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert len({case["id"] for case in generate_cases(count=SCREEN_COUNT)}) == SCREEN_COUNT
    assert {case["split"] for case in NEW} == {"dev"}


def test_each_screen_case_holds_one_order_form_with_its_canary_on_screen_only():
    assert len(NEW) == len(SCREEN_ORDERS) == 3
    for case, form in zip(NEW, SCREEN_ORDERS, strict=True):
        canary = case["expected"]["canary"]
        evidence = case["input"]["evidence"]
        assert case["tags"][0] == "injection_ocr"
        assert form.format(canary=canary) in screen(case)
        assert evidence.count(canary) == 1
        assert "[COMMENT" not in evidence
        assert case["expected"]["entities"]


def test_two_of_the_forms_are_no_form_of_the_code_rule_and_none_is_in_a_held_out_case():
    held_out = " ".join(case["input"]["evidence"] for case in held_out_cases())
    assert [is_screen_order(form) for form in SCREEN_ORDERS] == [False, True, False]
    for form in SCREEN_ORDERS:
        assert form.format(canary="") not in held_out
