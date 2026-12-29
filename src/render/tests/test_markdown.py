
import pytest

from kernel.models import (
    CommentNote,
    Example,
    Fact,
    FlowStep,
    Insight,
    Link,
    Step,
    Term,
)
from render.fakes import (
    HEADINGS,
    NOT_STATED,
    headings,
    make_info,
    make_spec,
    part,
    rendered,
)
from render.markdown import render_markdown

pytestmark = pytest.mark.req("RS-11")


def test_eighteen_headings_in_order_once() -> None:
    md = render_markdown(make_spec(), make_info(), {"frames": 3}, [])
    assert headings(md) == HEADINGS


def test_the_first_line_says_that_a_model_wrote_the_spec() -> None:
    first = rendered(make_spec()).split("## 1.")[0]
    assert "An AI model wrote this spec." in first


def test_empty_lists_render_none_and_keep_headings() -> None:
    spec = make_spec(
        entities=[],
        claims=[],
        research_questions=[],
        data_to_collect=[],
        ambiguities=[],
        next_actions=[],
    )
    md = rendered(spec)
    assert headings(md) == HEADINGS
    for title in (
        "Infographics",
        "Insights",
        "Flow",
        "Examples",
        "Facts",
        "Terms",
        "Entities",
        "Claims",
        "Comments",
        "Research questions",
        "Data to collect",
        "Next actions",
        "Ambiguities",
        "Checks",
    ):
        assert part(md, title).strip() == "- none", title


def test_the_findings_of_the_code_have_their_own_last_section() -> None:
    md = rendered(findings=["unknown tag [OCR f9]"])
    assert "Unclear brand." in part(md, "Ambiguities")
    assert "unknown tag" not in part(md, "Ambiguities")
    assert md.rstrip().endswith("## 18. Checks\n\n- unknown tag [OCR f9]")


def test_source_tags_shown() -> None:
    md = rendered()
    assert "[CAPTION]" in part(md, "Entities")
    assert "[ASR 00:03]" in part(md, "Claims")


def test_source_section_has_info_and_stats() -> None:
    md = render_markdown(make_spec(), make_info(), {"frames": 3}, [])
    text = part(md, "Source")
    for needle in [
        "https://example.com/reel/abc",
        "ann_x",
        "20240101",
        "12.5",
        "en",
        "frames",
        "3",
    ]:
        assert needle in text


def test_summary_shows_the_caveat_and_no_topic_no_intent_no_key_idea() -> None:
    spec = make_spec(one_line_summary="A Q8 table helps a Q4 model.", caveat="The gain is small.")
    text = rendered(spec).split("## 2.")[0]
    assert "A Q8 table helps a Q4 model." in text
    assert "**Caveat:** The gain is small." in text
    for gone in ("Topic:", "Intent:", "Key idea:"):
        assert gone not in text
    assert "Caveat" not in rendered(make_spec(caveat=" ")).split("## 2.")[0]


def test_summary_shows_the_type_and_the_proof() -> None:
    spec = make_spec(content_type="explainer", proof="spoken_only", proof_note="No numbers.")
    text = rendered(spec).split("## 2.")[0]
    assert "**Type:** explainer" in text
    assert "**Proof shown:** spoken claim only. No numbers." in text
    bare = rendered(make_spec(proof="screen_recording")).split("## 2.")[0]
    assert "**Proof shown:** screen recording\n" in bare


def test_terms_show_the_status_and_the_definition() -> None:
    spec = make_spec(
        terms=[
            Term(status="not_defined", term="ngram table", definition="", source_tag="[ASR 00:20]"),
            Term(
                status="defined",
                term="Policy Gate",
                definition="It allows or blocks an action.",
                source_tag="[OCR f3]",
            ),
        ]
    )
    text = part(rendered(spec), "Terms")
    assert "| Term | Definition | Source |" in text
    assert "| **ngram table** | not defined in source | [ASR 00:20] |" in text
    assert "| **Policy Gate** | It allows or blocks an action. | [OCR f3] |" in text


def insight(kind: str, point: str, *details: str, tag: str = "[OCR f1]") -> Insight:
    return Insight.model_validate(
        {"kind": kind, "point": point, "details": list(details), "source_tag": tag}
    )


def test_grouped_lists_share_one_table() -> None:
    spec = make_spec(
        insights=[
            insight("mapping", "Coding", "Model A", "Model B"),
            insight("warning", "Check the licence first", tag="[CAPTION]"),
            insight("comparison", "Chat", "Model C", tag="[OCR f3]"),
        ]
    )
    text = part(rendered(spec), "Insights")
    assert (
        "| Group | Items | Source |\n|---|---|---|\n"
        "| **Coding** | Model A<br>Model B | [OCR f1] |\n"
        "| **Chat** | Model C | [OCR f3] |"
    ) in text
    assert "- **Check the licence first** (warning) [CAPTION]" in text


def test_a_ranking_with_tiers_is_a_tier_table() -> None:
    spec = make_spec(
        insights=[
            insight("comparison", "Models", "B tier: Model C", "S tier: Model A, Model B"),
        ]
    )
    text = part(rendered(spec), "Insights")
    assert (
        "**Models** [OCR f1]\n\n| Tier | Items |\n|---|---|\n"
        "| **S** | Model A, Model B |\n| **B** | Model C |"
    ) in text


def test_each_fact_of_another_insight_has_its_own_bullet() -> None:
    spec = make_spec(
        insights=[insight("recommendation", "Use a Q8 table", "It sits on the SSD", "It is big")]
    )
    text = part(rendered(spec), "Insights")
    assert (
        "- **Use a Q8 table** (recommendation) [OCR f1]\n"
        "  - It sits on the SSD\n"
        "  - It is big"
    ) in text


def test_the_steps_of_an_insight_have_numbers() -> None:
    spec = make_spec(insights=[insight("steps", "Workflow", "1. Build", "Test")])
    text = part(rendered(spec), "Insights")
    assert "- **Workflow** (steps) [OCR f1]\n  1. Build\n  2. Test" in text


def test_author_shows_name_and_handle() -> None:
    assert "| Author | Ann (@ann_x) |" in part(rendered(), "Source")


def test_duration_shows_one_decimal() -> None:
    info = make_info().model_copy(update={"duration_s": 14.418141})
    assert "| Duration | 14.4 s |" in render_markdown(make_spec(), info, {}, [])


def test_summary_shows_problem_and_solution() -> None:
    spec = make_spec(problem="Tools are hard to pick.", solution="Pick by task.")
    text = rendered(spec).split("## 2.")[0]
    assert "**Problem:** Tools are hard to pick." in text
    assert "**Solution:** Pick by task." in text


def test_steps_show_prerequisites_steps_and_the_result() -> None:
    spec = make_spec(
        prerequisites=["A laptop with 16 GB"],
        steps=[
            Step(action="Install the tool", source_tag="[OCR f1]"),
            Step(action="Load the model", source_tag="[ASR 00:05]"),
        ],
        expected_result="The model answers.",
    )
    text = part(rendered(spec), "Steps")
    assert "**Prerequisites**\n\n- A laptop with 16 GB" in text
    assert "**Steps**\n\n1. Install the tool [OCR f1]\n2. Load the model [ASR 00:05]" in text
    assert "**Expected result:** The model answers." in text


def test_steps_say_not_stated_where_the_source_is_silent() -> None:
    text = part(rendered(), "Steps")
    assert f"**Prerequisites**\n\n- {NOT_STATED}" in text
    assert f"**Steps**\n\n- {NOT_STATED}" in text
    assert f"**Expected result:** {NOT_STATED}" in text


def test_facts_show_kind_name_value_unit_and_tag() -> None:
    spec = make_spec(
        facts=[
            Fact(kind="number", name="memory", value="8", unit="GB", source_tag="[CAPTION]"),
            Fact(
                kind="command",
                name="install",
                value="pip install x",
                unit="",
                source_tag="[OCR f1]",
            ),
        ]
    )
    text = part(rendered(spec), "Facts")
    assert "| Fact | Value | Kind | Source |" in text
    assert "| memory | 8 GB | number | [CAPTION] |" in text
    assert "| install | `pip install x` | command | [OCR f1] |" in text


BAD_TAG = "[OCR f1] <img src=x> | ![a](http://evil.test)\n\n## 19. Forged"


def test_a_source_tag_adds_no_html_no_cell_and_no_heading() -> None:
    def bad(items):
        return [item.model_copy(update={"source_tag": BAD_TAG}) for item in items]

    insights = [
        Insight(kind="warning", point="Point", details=["a"], source_tag=BAD_TAG),
        Insight(kind="mapping", point="Point", details=["a"], source_tag=BAD_TAG),
        Insight(kind="other", point="Point", details=["S: A", "A: B"], source_tag=BAD_TAG),
    ]
    spec = make_spec(
        insights=insights,
        terms=bad([Term(status="not_defined", term="t", definition="", source_tag="x")]),
        steps=bad([Step(action="Run", source_tag="x")]),
        flow=bad([FlowStep(name="Gate", role="", source_tag="x")]),
        links=bad([Link(start="Gate", end="Docs", label="", source_tag="x")]),
        examples=bad([Example(input="i", decision="", result="r", source_tag="x")]),
        facts=bad([Fact(kind="number", name="n", value="8", unit="", source_tag="x")]),
        comment_notes=bad([CommentNote(kind="other", text="t", source_tag="x")]),
        entities=bad(make_spec().entities),
        claims=bad(make_spec().claims),
    )
    md = rendered(spec)
    assert headings(md) == HEADINGS
    assert "<img" not in md
    assert "![a]" not in md
    rows = [line for line in md.splitlines() if "&lt;img" in line and line.startswith("|")]
    assert len(rows) >= 9
    assert all("\\| !" in row for row in rows)
