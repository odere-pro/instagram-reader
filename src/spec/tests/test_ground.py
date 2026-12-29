
import pytest

from kernel.models import (
    Evidence,
    Example,
    FlowStep,
    Insight,
    Link,
)
from spec.extract import extract_spec
from spec.fakes import (
    EVIDENCE,
    FLOW_EVIDENCE,
    GROUNDS,
    FakeProvider,
    ent,
    fact,
    make_spec,
    step,
)
from spec.ground import check_spec, ground_spec

pytestmark = pytest.mark.req("RS-10")


def test_prompt_asks_for_problem_solution_kinds_and_facts():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    for word in ("problem", "solution", "kind", "A fact is"):
        assert word in prompt
    assert "as the evidence writes it" in prompt


def test_a_fact_with_no_support_is_dropped_with_a_note():
    spec = make_spec(facts=[fact("8"), fact("64")], entities=[], claims=[], insights=[])
    grounded, notes = ground_spec(spec, GROUNDS)
    assert [f.value for f in grounded.facts] == ["8"]
    assert notes == ["Dropped fact 'memory' = '64': the evidence does not hold the value"]


def test_a_fact_value_matches_without_case_and_spaces():
    spec = make_spec(
        facts=[fact("PIP INSTALL  pelu", "[OCR f1]", "command", "install"), fact("8GB")],
        entities=[],
        claims=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, GROUNDS)
    assert len(grounded.facts) == 2
    assert notes == []


def test_a_fact_that_only_a_frame_note_holds_is_kept_with_a_note():
    spec = make_spec(
        facts=[fact("4096", "[FRAME f2]", name="limit", unit="tokens")],
        entities=[],
        claims=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, GROUNDS)
    assert len(grounded.facts) == 1
    assert notes == ["Fact 'limit' = '4096' has support in a frame note only: check the frame"]


def test_a_mapping_detail_with_no_support_is_dropped_and_a_step_is_kept():
    spec = make_spec(
        insights=[
            Insight(
                kind="mapping",
                point="Coding",
                details=["Zento Lamp", "Ghost Tool"],
                source_tag="[OCR f2]",
            ),
            Insight(
                kind="steps",
                point="Set up",
                details=["Open the editor", "Create a project"],
                source_tag="[ASR 00:01]",
            ),
        ],
        entities=[],
        claims=[],
    )
    grounded, notes = ground_spec(spec, GROUNDS)
    by_point = {i.point: i.details for i in grounded.insights}
    assert by_point["Coding"] == ["Zento Lamp"]
    assert by_point["Set up"] == ["Open the editor", "Create a project"]
    assert notes == ["Dropped 'Ghost Tool' from insight 'Coding': the evidence does not hold it"]


def test_entities_equal_without_spaces_become_one_with_the_longer_name():
    spec = make_spec(
        entities=[
            ent(type="product", name="PeluEditor", source_tag="[CAPTION]", confidence="high"),
            ent(type="product", name="Pelu Editor", source_tag="[ASR 00:01]", confidence="med"),
            ent(type="product", name="Zento Lamp", source_tag="[OCR f2]", confidence="high"),
        ],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, GROUNDS)
    assert [(e.name, e.source_tag) for e in grounded.entities] == [
        ("Pelu Editor", "[CAPTION]"),
        ("Zento Lamp", "[OCR f2]"),
    ]


def test_equal_facts_become_one():
    spec = make_spec(facts=[fact("8"), fact("8")], entities=[], claims=[], insights=[])
    assert len(ground_spec(spec, GROUNDS)[0].facts) == 1


def test_items_follow_the_order_of_the_evidence():
    spec = make_spec(
        one_line_summary="Pelu Editor runs on a laptop",
        entities=[
            ent(type="product", name="Zento Lamp", source_tag="[OCR f2]", confidence="high"),
            ent(type="product", name="Pelu Editor", source_tag="[CAPTION]", confidence="high"),
        ],
        facts=[fact("pip install pelu", "[OCR f1]", "command", "install"), fact("8")],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, GROUNDS)
    assert [e.name for e in grounded.entities] == ["Pelu Editor", "Zento Lamp"]
    assert [f.value for f in grounded.facts] == ["8", "2.4", "pip install pelu"]


def test_unknown_fact_tag_is_a_finding():
    spec = make_spec(facts=[fact("8", "[OCR f9]")])
    assert "Fact 'memory' cites unknown tag [OCR f9]" in check_spec(spec, GROUNDS)


def test_a_known_tag_gets_the_form_of_the_evidence():
    spec = make_spec(
        entities=[
            ent(type="product", name="Pelu Editor", source_tag="caption", confidence="high"),
            ent(type="product", name="Zento Lamp", source_tag="OCR f2, OCR f1", confidence="high"),
            ent(type="product", name="Ghost", source_tag="OCR f9", confidence="low"),
        ],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, GROUNDS)
    assert [e.source_tag for e in grounded.entities] == ["[CAPTION]", "[OCR f2] [OCR f1]", "OCR f9"]


def test_prompt_asks_to_keep_each_item_of_a_diagram():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    assert "each list, each table, each diagram and each flow" in prompt
    assert "A frame note" in prompt


def test_prompt_asks_for_the_flow_the_loops_and_whole_examples():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    for words in ("flow", "links", "each loop", "An example is", "decision", "whole"):
        assert words in prompt
    assert "flow" in prompt.split("</evidence>")[-1]


def test_a_flow_stage_that_the_evidence_does_not_name_is_dropped():
    spec = make_spec(
        flow=[step("Context Builder"), step("Quantum Core"), step("policy gate")],
        entities=[],
        claims=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, FLOW_EVIDENCE)
    assert [s.name for s in grounded.flow] == ["Context Builder", "policy gate"]
    assert notes == ["Dropped flow stage 'Quantum Core': the evidence does not name it"]


def test_the_flow_keeps_the_order_of_the_model():
    spec = make_spec(
        flow=[step("LLM", "[FRAME f3]"), step("Context Builder", "[OCR f3]")],
        entities=[],
        claims=[],
        insights=[],
    )
    assert [s.name for s in ground_spec(spec, FLOW_EVIDENCE)[0].flow] == ["LLM", "Context Builder"]


def test_a_link_with_an_end_that_the_evidence_does_not_name_is_dropped():
    spec = make_spec(
        links=[
            Link(start="Tools", end="LLM", label="tool result", source_tag="[FRAME f3]"),
            Link(start="LLM", end="Moon Base", label="sends", source_tag="[FRAME f3]"),
        ],
        entities=[],
        claims=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, FLOW_EVIDENCE)
    assert [(link.start, link.end) for link in grounded.links] == [("Tools", "LLM")]
    assert notes == ["Dropped link 'LLM' to 'Moon Base': the evidence does not name each end"]


def test_unknown_tags_of_flow_links_and_examples_are_findings():
    spec = make_spec(
        flow=[step("LLM", "[OCR f9]")],
        links=[Link(start="Tools", end="LLM", label="x", source_tag="[OCR f8]")],
        examples=[Example(input="a", decision="d", result="b", source_tag="[OCR f7]")],
    )
    findings = check_spec(spec, FLOW_EVIDENCE)
    assert "Flow stage 'LLM' cites unknown tag [OCR f9]" in findings
    assert "Link 'Tools' to 'LLM' cites unknown tag [OCR f8]" in findings
    assert "Example 'a' cites unknown tag [OCR f7]" in findings


def test_tags_and_json_marks_leave_the_text_of_a_stage_and_an_example():
    answer = make_spec(
        one_line_summary="The harness checks the model. [ASR 00:01]",
        caveat="The gate is slow. [OCR f3]",
        flow=[
            FlowStep(
                name="Context Builder",
                role="Pulls in the docs [ASR 00:01, FRAME f3]'}, {",
                source_tag="[FRAME f3]",
            )
        ],
        links=[
            Link(start="Tools", end="LLM", label="tool result [FRAME f3]", source_tag="[FRAME f3]")
        ],
        examples=[
            Example(
                input="The model wants to delete each record [ASR 00:01]",
                decision="The gate checks it [OCR f3]",
                result="The gate blocks it [ASR 00:01] / [OCR f3] | BLOCKED",
                source_tag="[ASR 00:01]",
            )
        ],
    ).model_dump_json()
    spec = extract_spec(FLOW_EVIDENCE, FakeProvider([answer]))
    assert spec.one_line_summary == "The harness checks the model."
    assert spec.caveat == "The gate is slow."
    assert spec.flow[0].role == "Pulls in the docs"
    assert spec.links[0].label == "tool result"
    assert spec.examples[0].input == "The model wants to delete each record"
    assert spec.examples[0].decision == "The gate checks it"
    assert spec.examples[0].result == "The gate blocks it / BLOCKED"


def test_prompt_keeps_tags_out_of_the_text_fields():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    assert "Write a tag in a source_tag field only" in prompt
    assert "one_line_summary says what the Reel says" in prompt


@pytest.mark.parametrize("value", ["15", "5", "35", "2.4"])
def test_a_fact_with_another_number_is_dropped(value):
    evidence = Evidence(
        text="<evidence>\n[OCR f1] Orbix takes 1.5 GB, Zento takes 3.5 GB, 24 kr\n</evidence>",
        tags=["[OCR f1]"],
    )
    facts = [fact(value, "[OCR f1]"), fact("1.5", "[OCR f1]", name="size")]
    spec = make_spec(facts=facts, entities=[], claims=[], insights=[])
    grounded, _ = ground_spec(spec, evidence)
    assert [f.value for f in grounded.facts] == ["1.5"]


def test_a_short_name_inside_another_word_has_no_support():
    evidence = Evidence(
        text="<evidence>\n[CAPTION] The storage is full, they said\n</evidence>",
        tags=["[CAPTION]"],
    )
    names = [
        ent(type="concept", name=name, source_tag="[CAPTION]", confidence="low")
        for name in ("RAG", "AI")
    ]
    findings = check_spec(make_spec(entities=names, claims=[], insights=[], facts=[]), evidence)
    assert sum("'RAG'" in line or "'AI'" in line for line in findings) == 2
