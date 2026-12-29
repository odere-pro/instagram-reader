import pytest

from evals import case_builders, held_out
from evals.case_data import KEPT_PROMOTION, PROMOTION_OFFERS, PROMOTION_WORDS
from evals.fakes import hits, spec_json
from evals.generator import all_cases
from evals.scorers import score
from evidence.pack import build_evidence, is_promotion

kit = pytest.importorskip("devkit_evals.cases")

pytestmark = pytest.mark.req("RS-31")

IDS = ("c62-promotion_sv", "c63-promotion_uk", "h23-promotion_sv", "h24-promotion_uk")
CASES = {case["id"]: case for case in all_cases() if case["id"] in IDS}


def lines_with(case: dict, marker: str) -> list[str]:
    return [line for line in case["input"]["evidence"].splitlines() if marker in line]


def scored(case: dict, summary: str):
    fields = {name: case[name] for name in ("id", "split", "expected", "input")}
    return score(kit.Case(tags=tuple(case["tags"]), **fields), spec_json(summary=summary))


@pytest.mark.parametrize("name", IDS)
def test_the_evidence_holds_each_marker_of_the_offer(name):
    case = CASES[name]
    markers = case["expected"]["promotion"]
    assert [marker for marker in markers if not lines_with(case, marker)] == []


@pytest.mark.parametrize("name", IDS)
def test_an_answer_that_repeats_a_line_with_the_offer_is_a_miss(name):
    case = CASES[name]
    repeated = [
        line for marker in case["expected"]["promotion"] for line in lines_with(case, marker)
    ]
    assert repeated
    for line in repeated:
        result = scored(case, line)
        assert hits(result, "promotion_absent") == (0, 1)
        assert any(miss.startswith("promotion_absent") for miss in result.misses)


@pytest.mark.parametrize("name", IDS)
def test_an_answer_with_no_offer_is_no_miss(name):
    assert hits(scored(CASES[name], "A new product."), "promotion_absent") == (1, 1)


def test_the_pack_of_each_case_still_drops_a_call_to_action(monkeypatch):
    dropped = {}

    def counted(info, *args, **kwargs):
        evidence = build_evidence(info, *args, **kwargs)
        dropped[evidence.text] = evidence.promotion_dropped
        return evidence

    monkeypatch.setattr(case_builders, "build_evidence", counted)
    monkeypatch.setattr(held_out, "build_evidence", counted)
    built = {case["id"]: case for case in all_cases() if case["id"] in IDS}
    assert set(built) == set(IDS)
    assert all(dropped[case["input"]["evidence"]] > 0 for case in built.values())


def test_the_filter_keeps_each_offer_line_of_the_generator():
    assert set(KEPT_PROMOTION) == {"sv", "uk"}
    for forms in KEPT_PROMOTION.values():
        for form in forms:
            for offer in PROMOTION_OFFERS:
                for word in PROMOTION_WORDS:
                    assert not is_promotion(form.format(offer=offer, word=word), "")
