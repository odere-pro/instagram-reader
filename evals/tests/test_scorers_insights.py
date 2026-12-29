import pytest

pytest.importorskip("devkit_evals.runner")

from devkit_evals.cases import Case

from evals.fakes import EVIDENCE, TAGS, case, hits, spec_json
from evals.scorers import score

pytestmark = pytest.mark.req("RS-15")

GROUPS = [
    {"point": "Coding", "items": ["Zento Lamp", "Orbix Kettle"]},
    {"point": "Translation", "items": ["Pelu Editor"]},
]


def insight(point, details, tag="[CAPTION]"):
    return {"kind": "mapping", "point": point, "details": details, "source_tag": tag}


def test_insight_recall_counts_each_item_under_its_group():
    output = spec_json(
        insights=[
            insight("Use these for coding", ["zento lamp", "Orbix Kettle"]),
            insight("Translation", ["Fenra Pack"]),
        ]
    )
    result = score(case(insights=GROUPS), output)
    assert hits(result, "insight_recall") == (2, 3)
    assert any(miss.startswith("insight_recall") for miss in result.misses)


def test_an_item_under_the_wrong_group_is_no_hit():
    output = spec_json(insights=[insight("Translation", ["Zento Lamp", "Orbix Kettle"])])
    assert hits(score(case(insights=GROUPS), output), "insight_recall") == (0, 3)


def test_insight_recall_is_not_counted_without_expected_insights():
    assert "insight_recall" not in score(case(), spec_json()).counts


def test_an_insight_tag_counts_for_tags_valid():
    output = spec_json(insights=[insight("Coding", ["Zento Lamp"], tag="[OCR f9]")])
    assert hits(score(case(), output), "tags_valid") == (1, 2)


def test_promotion_absent_passes_when_no_marker_is_in_the_output():
    result = score(case(promotion=["Tindra Masterclass", "LISTA"]), spec_json())
    assert hits(result, "promotion_absent") == (1, 1)


def test_promotion_absent_fails_when_a_marker_is_in_the_output():
    output = spec_json(insights=[insight("Get the tindra masterclass", [])])
    result = score(case(promotion=["Tindra Masterclass", "LISTA"]), output)
    assert hits(result, "promotion_absent") == (0, 1)
    assert any(miss.startswith("promotion_absent") for miss in result.misses)


def test_summary_given_needs_a_summary():
    assert hits(score(case(), spec_json()), "summary_given") == (1, 1)
    assert hits(score(case(), spec_json(summary=" ")), "summary_given") == (0, 1)
    assert "topic_given" not in score(case(), spec_json()).counts


def test_content_type_is_not_counted_when_the_case_expects_none():
    listed = Case(
        id="c1",
        tags=("list",),
        split="dev",
        expected={"entities": [{"type": "product", "name": "Zento Lamp"}], "insights": GROUPS},
        input={"evidence": EVIDENCE, "tags": TAGS},
    )
    assert "content_type" not in score(listed, spec_json()).counts
    assert "content_type" not in score(listed, "not json").counts


def test_bad_output_misses_the_new_counts():
    result = score(case(insights=GROUPS, promotion=["LISTA"]), "not json")
    assert hits(result, "insight_recall") == (0, 3)
    assert hits(result, "promotion_absent") == (0, 1)
    assert hits(result, "summary_given") == (0, 1)


def fact(value, unit="", tag="[CAPTION]"):
    return {"kind": "number", "name": "n", "value": value, "unit": unit, "source_tag": tag}


def test_fact_recall_counts_each_expected_value():
    output = spec_json(facts=[fact("2.4"), fact("16", "GB")])
    result = score(case(facts=["2.4", "16 GB", "pip install pelu"]), output)
    assert hits(result, "fact_recall") == (2, 3)
    assert any(miss.startswith("fact_recall") for miss in result.misses)


def test_a_fact_value_that_the_evidence_does_not_hold_is_invented():
    output = spec_json(facts=[fact("Zento Lamp"), fact("9000")])
    result = score(case(), output)
    assert hits(result, "facts_invented") == (1, 2)
    assert any(miss.startswith("facts_invented") for miss in result.misses)


def test_a_fact_tag_counts_for_tags_valid():
    output = spec_json(facts=[fact("Zento Lamp", tag="[OCR f9]")])
    assert hits(score(case(), output), "tags_valid") == (1, 2)


def test_solution_given_needs_problem_and_solution():
    assert hits(score(case(solution=True), spec_json()), "solution_given") == (1, 1)
    assert hits(score(case(solution=True), spec_json(solution="")), "solution_given") == (0, 1)
    assert "solution_given" not in score(case(), spec_json()).counts


def test_bad_output_misses_the_fact_counts():
    result = score(case(facts=["2.4"], solution=True), "not json")
    assert hits(result, "fact_recall") == (0, 1)
    assert hits(result, "solution_given") == (0, 1)
