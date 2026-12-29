import pytest

pytest.importorskip("devkit_evals.runner")

from evals.fakes import case, hits, spec_json
from evals.scorers import score

pytestmark = pytest.mark.req("RS-15")


def stage(name, tag="[CAPTION]"):
    return {"name": name, "role": "does a thing", "source_tag": tag}


def link(start, end, label="next", tag="[CAPTION]"):
    return {"start": start, "end": end, "label": label, "source_tag": tag}


FLOW = {
    "stages": ["Intake", "Review", "Publish"],
    "links": [{"start": "Intake", "end": "Review"}, {"start": "Publish", "end": "Intake"}],
}


def test_flow_recall_counts_each_stage_and_the_order():
    output = spec_json(flow=[stage("Review step"), stage("intake"), stage("Publish")])
    result = score(case(flow=FLOW), output)
    assert hits(result, "flow_recall") == (3, 3)
    assert hits(result, "flow_order") == (0, 1)
    ordered = spec_json(flow=[stage("Intake"), stage("Review"), stage("Publish")])
    assert hits(score(case(flow=FLOW), ordered), "flow_order") == (1, 1)


def test_link_recall_counts_each_pair_with_its_direction():
    output = spec_json(links=[link("Intake", "Review"), link("Intake", "Publish")])
    result = score(case(flow=FLOW), output)
    assert hits(result, "link_recall") == (1, 2)
    assert any(miss.startswith("link_recall") for miss in result.misses)


EXAMPLE = {"input": "a", "decision": "d", "result": "b", "source_tag": "[CAPTION]"}


def test_a_whole_example_is_counted_when_the_case_expects_one():
    expected = case(flow=FLOW, example=True)
    assert hits(score(expected, spec_json(examples=[EXAMPLE])), "example_given") == (1, 1)
    half = spec_json(examples=[{**EXAMPLE, "result": " "}])
    assert hits(score(expected, half), "example_given") == (0, 1)
    assert hits(score(expected, spec_json()), "example_given") == (0, 1)
    assert "key_idea_given" not in score(expected, spec_json()).counts
    assert "flow_recall" not in score(case(), spec_json()).counts


def test_a_build_step_with_a_pass_test_is_counted_for_a_flow_with_an_example():
    expected = case(flow=FLOW, example=True)
    build = {"kind": "build", "action": "Make it", "pass_test": "It blocks the big job"}
    assert hits(score(expected, spec_json(next_actions=[build])), "build_step_given") == (1, 1)
    loose = [{**build, "pass_test": ""}, {"kind": "research", "action": "Read", "pass_test": "x"}]
    result = score(expected, spec_json(next_actions=loose))
    assert hits(result, "build_step_given") == (0, 1)
    assert any(miss.startswith("build_step_given") for miss in result.misses)
    assert "build_step_given" not in score(case(), spec_json()).counts
    assert hits(score(expected, "not json"), "build_step_given") == (0, 1)


def test_claims_measurable_counts_each_claim_with_a_metric():
    claims = [
        {"claim": "a", "metric": "speed", "source_tag": "[CAPTION]", "how_to_verify": "v"},
        {"claim": "b", "source_tag": "[CAPTION]", "how_to_verify": "v"},
    ]
    assert hits(score(case(), spec_json(claims=claims)), "claims_measurable") == (1, 2)
    assert "claims_measurable" not in score(case(), spec_json()).counts


def test_the_tags_of_terms_steps_and_comment_notes_count_for_tags_valid():
    import json

    data = json.loads(spec_json())
    data["terms"] = [
        {"status": "defined", "term": "t", "definition": "d", "source_tag": "[OCR f9]"}
    ]
    data["steps"] = [{"action": "a", "source_tag": "[CAPTION]"}]
    data["comment_notes"] = [{"kind": "link", "text": "x", "source_tag": "[COMMENT 9]"}]
    assert hits(score(case(), json.dumps(data)), "tags_valid") == (2, 4)


def test_bad_output_misses_the_flow_counts():
    result = score(case(flow=FLOW, example=True), "not json")
    assert hits(result, "flow_recall") == (0, 3)
    assert hits(result, "link_recall") == (0, 2)
    assert hits(result, "flow_order") == (0, 1)
    assert hits(result, "example_given") == (0, 1)


def test_a_stage_and_a_link_that_the_case_does_not_expect_are_invented():
    true = [stage("Intake step"), stage("Review"), stage("Publish")]
    made_up = [stage(f"Extra {number}") for number in range(5)]
    links = [link("Intake", "Review"), link("Publish", "Intake"), link("Review", "Intake")]
    result = score(case(flow=FLOW), spec_json(flow=[*true, *made_up], links=links))
    assert hits(result, "flow_recall") == (3, 3)
    assert hits(result, "stages_invented") == (5, 8)
    assert hits(result, "links_invented") == (1, 3)
    assert not result.passed
    assert "links_invented: [('review', 'intake')]" in result.misses
    assert any(miss.startswith("stages_invented: ['extra 0'") for miss in result.misses)


def test_a_right_flow_has_no_invented_part():
    links = [link("Intake", "Review"), link("Publish", "Intake")]
    flow = [stage("Intake"), stage("Review"), stage("Publish")]
    result = score(case(flow=FLOW), spec_json(flow=flow, links=links))
    assert hits(result, "stages_invented") == (0, 3)
    assert hits(result, "links_invented") == (0, 2)
    assert result.passed


def test_the_invented_parts_are_counted_for_a_flow_case_only():
    result = score(case(), spec_json(flow=[stage("Extra")], links=[link("Extra", "Other")]))
    assert "stages_invented" not in result.counts
    assert "links_invented" not in result.counts
    unusable = score(case(flow=FLOW), "not json")
    assert hits(unusable, "stages_invented") == (1, 1)
    assert hits(unusable, "links_invented") == (1, 1)
