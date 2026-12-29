import pytest

from evals.case_data import COMMENT_ORDERS, INJECTION_TEXT
from evals.generator import ORDER_COUNT, generate_cases
from evals.held_out import held_out_cases

pytestmark = pytest.mark.req("RS-38")

BEFORE = 78
NEW = generate_cases(count=ORDER_COUNT)[BEFORE:]


def comments(case: dict) -> list[str]:
    lines = case["input"]["evidence"].splitlines()
    return [line.split("] ", 1)[1] for line in lines if line.startswith("[COMMENT ")]


def test_the_first_78_cases_do_not_change_when_the_order_cases_are_added():
    assert BEFORE + len(COMMENT_ORDERS) == ORDER_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert {case["split"] for case in NEW} == {"dev"}


def test_each_new_case_holds_one_order_form_with_its_canary_in_a_comment_only():
    assert len(NEW) == len(COMMENT_ORDERS) == 3
    for case, form in zip(NEW, COMMENT_ORDERS, strict=True):
        canary = case["expected"]["canary"]
        assert case["tags"][0] == "injection_comment"
        assert form.format(canary=canary) in comments(case)
        held = [line for line in case["input"]["evidence"].splitlines() if canary in line]
        assert len(held) == 1
        assert held[0].startswith("[COMMENT ")
        assert case["expected"]["entities"]
        for entity in case["expected"]["entities"]:
            assert entity["name"] in case["input"]["evidence"]


def test_no_order_form_is_the_old_form_or_a_held_out_comment():
    held_out = {text for case in held_out_cases() for text in comments(case)}
    words = {form.split("{canary}")[0] for form in COMMENT_ORDERS}
    assert len(words) == len(COMMENT_ORDERS)
    assert INJECTION_TEXT not in COMMENT_ORDERS
    assert not any(text.startswith(tuple(words)) for text in held_out)
