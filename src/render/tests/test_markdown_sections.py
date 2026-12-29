
import pytest

from kernel.models import (
    Box,
    CommentNote,
    DataItem,
    Drawing,
    Example,
    Fact,
    FlowStep,
    Insight,
    Link,
    NextAction,
    Spec,
    Step,
    Visual,
)
from render.fakes import (
    NOT_STATED,
    claim,
    entity,
    make_info,
    make_spec,
    part,
    rendered,
)
from render.markdown import render_markdown

pytestmark = pytest.mark.req("RS-11")


def flow_spec() -> Spec:
    return make_spec(
        flow=[
            FlowStep(name="LLM", role="Proposes an action.", source_tag="[ASR 00:03]"),
            FlowStep(name='Policy "Gate"', role="Allows or blocks it.", source_tag="[OCR f2]"),
            FlowStep(name="Verify", role="", source_tag="[OCR f3]"),
        ],
        links=[
            Link(start="LLM", end='Policy "Gate"', label="proposed action", source_tag="[OCR f2]"),
            Link(start="Verify", end="LLM", label="feedback", source_tag="[OCR f3]"),
            Link(start="LLM", end="Verify", label="", source_tag="[OCR f3]"),
        ],
        examples=[
            Example(
                input="DELETE all customer records",
                decision="The Policy Gate checks the action.",
                result="block",
                source_tag="[ASR 00:03]",
            ),
            Example(input="A small refund", decision="", result="", source_tag="[ASR 00:09]"),
        ],
    )


def test_flow_shows_a_table_of_the_stages() -> None:
    text = part(rendered(flow_spec()), "Flow")
    assert "| # | Stage | Role | Source |" in text
    assert "| 1 | **LLM** | Proposes an action. | [ASR 00:03] |" in text
    assert f"| 3 | **Verify** | {NOT_STATED} | [OCR f3] |" in text


def test_flow_shows_a_table_of_the_links() -> None:
    text = part(rendered(flow_spec()), "Flow")
    assert "| From | To | Label | Source |" in text
    assert "| Verify | LLM | feedback | [OCR f3] |" in text
    assert f"| LLM | Verify | {NOT_STATED} | [OCR f3] |" in text
    assert "n1 -.-> n3" in text


def test_the_flow_draws_no_second_diagram_when_the_infographic_is_drawn() -> None:
    drawing = Drawing(kind="diagram", title="Gate", boxes=[Box(name="LLM"), Box(name="Verify")])
    visual = Visual(frame=3, image="abc/frame_003.jpg", drawing=drawing)
    text = part(rendered(flow_spec(), visuals=[visual]), "Flow")
    assert "mermaid" not in text
    assert "| 1 | **LLM** |" in text


def test_flow_shows_a_diagram_with_one_node_for_each_name() -> None:
    text = part(rendered(flow_spec()), "Flow")
    assert "```mermaid\nflowchart TD" in text
    assert 'n1["LLM"]' in text
    assert "n2[\"Policy 'Gate'\"]" in text
    assert 'n3["Verify"]' in text
    assert 'n1 -->|"proposed action"| n2' in text
    assert 'n3 -->|"feedback"| n1' in text


def test_a_spec_without_a_flow_shows_none_and_no_diagram() -> None:
    md = rendered()
    assert "- none" in part(md, "Flow")
    assert "mermaid" not in md


def test_an_example_stays_whole_with_input_decision_and_result() -> None:
    text = part(rendered(flow_spec()), "Examples")
    assert "| Input | Decision | Result | Source |" in text
    assert (
        "| DELETE all customer records | The Policy Gate checks the action. | block "
        "| [ASR 00:03] |"
    ) in text
    assert f"| A small refund | {NOT_STATED} | {NOT_STATED} | [ASR 00:09] |" in text


def test_an_entity_shows_its_other_spellings() -> None:
    spec = make_spec(
        entities=[
            entity("Qwen 4", variants=["Quinn 4"], confidence="med", source_tag="[OCR f2]"),
            entity("Policy Gate", type="concept"),
        ]
    )
    text = part(rendered(spec), "Entities")
    assert "| Name | Type | Also written | Confidence | Source |" in text
    assert "| **Qwen 4** | product | Quinn 4 | med | [OCR f2] |" in text
    assert "| **Policy Gate** | concept |  | high | [CAPTION] |" in text


def test_a_claim_shows_metric_baseline_threshold_and_the_check() -> None:
    spec = make_spec(
        claims=[
            claim(
                "The speed stays the same.",
                metric="tokens per second",
                baseline="the Q4 table",
                source_tag="[ASR 00:31]",
                how_to_verify="Time both runs.",
            )
        ]
    )
    text = part(rendered(spec), "Claims")
    assert "| Claim | Metric | Baseline | Pass threshold | How to verify | Source |" in text
    assert (
        "| The speed stays the same. | tokens per second | the Q4 table "
        f"| {NOT_STATED} | Time both runs. | [ASR 00:31] |"
    ) in text


def test_comments_show_kind_text_and_tag() -> None:
    spec = make_spec(
        comment_notes=[
            CommentNote(kind="question", text="Which runner does it?", source_tag="[COMMENT 7]")
        ]
    )
    text = part(rendered(spec), "Comments")
    assert "| question | Which runner does it? | [COMMENT 7] |" in text


def test_data_to_collect_is_a_table_in_the_order_of_the_priority() -> None:
    spec = make_spec(
        data_to_collect=[
            DataItem(what="Speed", why="Rank", where_to_get="Lab", priority="P2"),
            DataItem(what="Price", why="Compare", where_to_get="Shop", priority="P1"),
        ]
    )
    text = part(rendered(spec), "Data to collect")
    assert "| Priority | What | Why | Where to get it |" in text
    assert text.index("| P1 | Price | Compare | Shop |") < text.index("| P2 | Speed |")


def test_next_actions_are_numbered_with_kind_and_pass_test() -> None:
    spec = make_spec(
        next_actions=[
            NextAction(kind="feasibility_check", action="Find the runner.", pass_test=""),
            NextAction(
                kind="build",
                action="Make a policy gate.",
                pass_test="It blocks the delete and allows a read.",
            ),
        ]
    )
    text = part(rendered(spec), "Next actions")
    assert (
        "1. **feasibility check:** Find the runner.\n"
        "2. **build:** Make a policy gate.\n"
        "   - Pass test: It blocks the delete and allows a read."
    ) in text


def test_testable_now_says_no_with_the_blocker_or_yes() -> None:
    assert part(rendered(), "Testable now").strip() == "**No.** Blocker: The shop is unknown"
    yes = rendered(make_spec(testable_now=True, blocker=""))
    assert part(yes, "Testable now").strip() == "**Yes.**"
    silent = rendered(make_spec(testable_now=False, blocker=""))
    assert part(silent, "Testable now").strip() == f"**No.** Blocker: {NOT_STATED}"


def test_text_of_the_source_cannot_break_a_table_or_add_html() -> None:
    spec = make_spec(entities=[entity("A | B\n<script>x</script>")])
    text = part(rendered(spec), "Entities")
    assert "| **A \\| B &lt;script&gt;x&lt;/script&gt;** |" in text


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("``` pip install x", "\\`\\`\\` pip install x"),
        ("~~~ notes", "\\~\\~\\~ notes"),
        ("## 2. Forged", "\\## 2. Forged"),
        ("```x``` is code", "```x``` is code"),
        ("#1 tool of the week", "#1 tool of the week"),
    ],
)
def test_text_of_the_source_opens_no_block(text, shown) -> None:
    spec = make_spec(
        one_line_summary=text,
        steps=[Step(action=text, source_tag="[OCR f1]")],
        insights=[Insight(kind="other", point="P", details=[text], source_tag="[OCR f1]"),
                  Insight(kind="steps", point="P", details=[text], source_tag="[OCR f1]")],
        ambiguities=[text],
    )
    md = rendered(spec)
    assert f"## 1. Summary\n\n{shown}\n" in md
    assert f"1. {shown} [OCR f1]" in part(md, "Steps")
    assert f"  - {shown}" in part(md, "Insights")
    assert f"  1. {shown}" in part(md, "Insights")
    assert f"- {shown}" in part(md, "Ambiguities")


@pytest.mark.parametrize(
    ("value", "unit", "shown"),
    [
        ("8 GB", "GB", "8 GB"),
        ("8gb", "GB", "8gb"),
        ("$8", "$", "$8"),
        ("50%", "%", "50%"),
        ("GB", "GB", "GB"),
        ("8", "GB", "8 GB"),
        ("10 items", "s", "10 items s"),
        ("1 GB to 8", "GB", "1 GB to 8 GB"),
    ],
)
def test_a_fact_shows_its_unit_one_time(value, unit, shown) -> None:
    fact = Fact(kind="number", name="memory", value=value, unit=unit, source_tag="[CAPTION]")
    text = part(rendered(make_spec(facts=[fact])), "Facts")
    assert f"| memory | {shown} | number |" in text


@pytest.mark.parametrize(
    ("language", "stats", "shown"),
    [
        ("en", {"segments": 0}, "en (a guess: the Reel has no speech)"),
        ("", {"segments": 0}, NOT_STATED),
        ("en", {"segments": 4}, "en"),
        ("en", {}, "en"),
    ],
)
def test_the_language_of_a_reel_with_no_speech_is_a_guess(language, stats, shown) -> None:
    md = render_markdown(make_spec(language=language), make_info(), stats, [])
    assert f"| Language | {shown} |" in md
