import pytest

from kernel.models import Arrow, Box, Drawing, TierItem, Visual
from render.fakes import NOT_STATED, part, rendered

pytestmark = pytest.mark.req("RS-36")


def shown(drawing: Drawing | None) -> str:
    visual = Visual(frame=44, image="abc/frame_044.jpg", drawing=drawing)
    return part(rendered(visuals=[visual]), "Infographics")


def harness() -> Drawing:
    return Drawing(
        kind="diagram",
        title="Harness",
        boxes=[
            Box(name="User Goal"),
            Box(
                name="Context Builder",
                number="1",
                detail="live facts",
                items=["Docs", "Data"],
                group="THE HARNESS",
            ),
            Box(name="LLM", shape="oval", group="THE HARNESS"),
            Box(name='Policy "Gate"', shape="diamond", group="THE HARNESS"),
            Box(name="Watcher"),
        ],
        arrows=[
            Arrow(start="User Goal", end="Context Builder", label="intent"),
            Arrow(start="LLM", end='Policy "Gate"', label="action"),
            Arrow(start="Watcher", end="LLM"),
        ],
    )


def test_the_infographic_shows_its_title_and_its_screenshot() -> None:
    text = shown(harness())
    assert "### Harness" in text
    assert '<img src="abc/frame_044.jpg" alt="Harness" width="360">' in text
    assert "Frame 44 of the Reel" in text


def test_a_diagram_keeps_the_frame_the_shapes_and_the_inner_items() -> None:
    text = shown(harness())
    assert "```mermaid\nflowchart TD" in text
    assert '    n1["User Goal"]' in text
    assert '    subgraph g1["THE HARNESS"]' in text
    assert '        n2["1 · Context Builder<br/>live facts<br/>Docs · Data"]' in text
    assert '        n3(["LLM"])' in text
    assert "        n4{\"Policy 'Gate'\"}" in text
    assert text.count("subgraph") == 1


def test_a_diagram_draws_an_arrow_with_words_solid_and_a_thin_line_dotted() -> None:
    text = shown(harness())
    assert 'n1 -->|"intent"| n2' in text
    assert "n5 -.-> n3" in text


def test_a_diagram_with_no_words_on_its_arrows_draws_solid_arrows_to_the_right() -> None:
    drawing = Drawing(
        kind="diagram",
        title="Request",
        direction="right",
        boxes=[Box(name="Server"), Box(name="Database")],
        arrows=[Arrow(start="Server", end="Database")],
    )
    text = shown(drawing)
    assert "flowchart LR" in text
    assert "n1 --> n2" in text


def test_a_label_cannot_add_html_or_end_the_diagram() -> None:
    drawing = Drawing(
        kind="diagram", title="X", boxes=[Box(name="<b>```\nclick"), Box(name="Safe")]
    )
    text = shown(drawing)
    assert 'n1["#lt;b#gt;\'\'\' click"]' in text


def test_a_tier_list_is_a_table_with_the_reasons() -> None:
    drawing = Drawing(
        kind="tier_list",
        title="Models",
        tiers=[
            TierItem(tier="S", item="Model A", reason="Workhorse"),
            TierItem(tier="D", item="Model B", reason=""),
        ],
    )
    assert (
        "| Tier | Item | Reason |\n|---|---|---|\n"
        f"| **S** | Model A | Workhorse |\n| **D** | Model B | {NOT_STATED} |"
    ) in shown(drawing)


def test_a_table_keeps_its_header_and_its_rows() -> None:
    drawing = Drawing(
        kind="table",
        title="Owners",
        columns=["folder", "owner"],
        rows=[["payments/", "pay team"], ["docs/", "docs team"]],
    )
    assert (
        "| folder | owner |\n|---|---|\n| payments/ | pay team |\n| docs/ | docs team |"
    ) in shown(drawing)


def test_an_infographic_with_no_drawing_still_shows_its_screenshot() -> None:
    text = shown(None)
    assert "### Frame 44" in text
    assert "abc/frame_044.jpg" in text
    assert "mermaid" not in text


def test_text_of_the_source_cannot_break_the_page() -> None:
    made = Drawing(
        kind="diagram",
        title="Gate\n\n# Big ![p](https://example.com/p.png)",
        boxes=[Box(name="%%{ Plan"), Box(name="40% done")],
    )
    text = shown(made)
    assert "### Gate # Big !\\[p]\\(https://example.com/p.png)" in text
    assert 'n1["#37;#37;{ Plan"]' in text
    assert 'n2["40% done"]' in text


def test_a_tier_that_is_not_known_says_so() -> None:
    made = Drawing(kind="tier_list", title="M", tiers=[TierItem(tier="", item="Oak", reason="")])
    assert f"| {NOT_STATED} | Oak | {NOT_STATED} |" in shown(made)


def test_a_picture_is_a_title_and_a_screenshot() -> None:
    text = shown(Drawing(kind="picture", title="The app"))
    assert "### The app" in text
    assert "frame_044.jpg" in text
    assert "- none" not in text
    assert "|" not in text
