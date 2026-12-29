import json
from pathlib import Path

import pytest

from kernel.models import Drawing
from visuals.draw import ATTEMPTS, draw_visuals
from visuals.fakes import EVIDENCE, FakeProvider, arrow, box, diagram, tier_list

pytestmark = pytest.mark.req("RS-36")

TEXTS = {3: "User Goal | Gate\nModelA | Model B", 9: "User Goal | Gate\nModelA | Model B"}
FRAMES = [Path(f"frame_{number}.jpg") for number in range(1, 10)]
NONE = Drawing(kind="none", title="A person").model_dump_json()
PICTURE = Drawing(kind="picture", title="A page").model_dump_json()
STEPS = ("User Goal", "Gate", "Model B")
CHAIN = diagram(
    boxes=[box(name) for name in STEPS],
    arrows=[arrow("User Goal", "Gate"), arrow("Gate", "Model B")],
)


def lines(*seen: str) -> str:
    asked = zip(CHAIN.arrows, seen, strict=False)
    rows = [{"start": a.start, "end": a.end, "line": line} for a, line in asked]
    return json.dumps({"answers": rows})


def test_a_chain_that_no_line_joins_is_a_list():
    provider = FakeProvider([CHAIN.model_dump_json(), lines("no", "no")])
    visuals, findings = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert [(v.drawing.kind, v.drawing.rows) for v in visuals] == [
        ("table", [[name] for name in STEPS])
    ]
    assert findings == ["Dropped the arrows of the list 'The gate': the frame shows no line"]
    question = provider.calls[1][0]
    assert "<rows>\nUser Goal | Gate\nGate | Model B\n</rows>" in question
    assert "untrusted" in question


def test_a_chain_loses_the_one_arrow_that_the_frame_does_not_show():
    provider = FakeProvider([CHAIN.model_dump_json(), lines("yes", "no")])
    visuals, findings = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert visuals[0].drawing.arrows == CHAIN.arrows[:1]
    assert findings == ["Dropped the arrow 'Gate' to 'Model B': the frame shows no line"]


@pytest.mark.parametrize("second", ["not json", lines("no"), lines("yes", "yes")])
def test_a_chain_stays_when_the_second_look_finds_its_lines_or_gives_no_answer(second):
    provider = FakeProvider([CHAIN.model_dump_json(), second])
    visuals, findings = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert [v.drawing for v in visuals] == [CHAIN]
    assert findings == []


@pytest.mark.parametrize(
    "arrows",
    [
        [arrow("User Goal", "Gate", "asks"), arrow("Gate", "Model B")],
        [arrow("User Goal", "Gate"), arrow("User Goal", "Model B")],
        [arrow("User Goal", "Gate"), arrow("Gate", "Model B"), arrow("Model B", "User Goal")],
    ],
)
def test_arrows_that_are_no_plain_chain_get_no_second_look(arrows):
    provider = FakeProvider([diagram(boxes=CHAIN.boxes, arrows=arrows).model_dump_json()])
    draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert len(provider.calls) == 1


def test_a_table_that_joins_the_words_of_two_boxes_is_a_repeat():
    table = Drawing(kind="table", title="Parts", rows=[["Gate User Goal"], ["Docs"]])
    provider = FakeProvider([table.model_dump_json(), diagram().model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, {3: "User Goal Gate Docs", 9: "User Goal Gate Docs"},
                              EVIDENCE, provider)
    assert [v.frame for v in visuals] == [9]


def test_a_chart_with_empty_points_is_a_picture_and_not_nothing():
    chart = Drawing(kind="chart", title="Views", columns=["Model A", "Model B"], rows=[["", ""]])
    provider = FakeProvider([chart.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert [v.drawing for v in visuals] == [Drawing(kind="picture", title="Views")]


def test_of_two_equal_lists_the_one_with_all_letters_stays():
    def listed(*names: str) -> str:
        rows = [[name] for name in names]
        return Drawing(kind="table", title="Steps", rows=rows).model_dump_json()

    provider = FakeProvider([listed("User Goal", "Gates"), listed("User Goal", "Gate")])
    texts = {2: "User Goal | Gates", 3: "User Goal | Gate"}
    visuals, _ = draw_visuals(FRAMES, texts, EVIDENCE, provider)
    assert [visual.frame for visual in visuals] == [2]


def test_a_picture_with_more_text_than_a_drawn_frame_stays():
    board = Drawing(kind="table", title="Board", rows=[["User Goal"], ["Gate"]])
    card = Drawing(kind="picture", title="Card").model_dump_json()
    texts = {
        2: "User Goal\nGate",
        3: "User Goal\nGate\nSteps to build\nIndex the documents\nCompare the results",
    }
    provider = FakeProvider([board.model_dump_json(), card, card])
    visuals, _ = draw_visuals(FRAMES, texts, EVIDENCE, provider)
    assert [visual.frame for visual in visuals] == [2, 3]


def test_a_picture_with_the_text_of_a_drawn_frame_is_left_out():
    board = Drawing(kind="table", title="Board", rows=[["User Goal"], ["Gate"]])
    card = Drawing(kind="picture", title="Card").model_dump_json()
    texts = {2: "User Goal\nGate\nModel B", 3: "User Goal\nGate"}
    provider = FakeProvider([board.model_dump_json(), card, card])
    visuals, _ = draw_visuals(FRAMES, texts, EVIDENCE, provider)
    assert [visual.frame for visual in visuals] == [2]


@pytest.mark.parametrize(
    ("second", "kind"),
    [([["User Goal"]], "picture"), ([["User Goal"], ["Gate"], ["Model B"]], "table")],
)
def test_the_screenshot_stays_when_the_second_look_draws_less_than_half(second, kind):
    names = ["User Goal", "Gate", "Model B", "ModelA"]
    first = Drawing(kind="picture", title="Card", rows=[[name] for name in names])
    again = Drawing(kind="table", title="Card", rows=second)
    provider = FakeProvider([first.model_dump_json(), again.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, {3: "\n".join(names)}, EVIDENCE, provider)
    assert [visual.drawing.kind for visual in visuals] == [kind]


BOARD = (("S", "Model A", ""), ("A", "Gate", ""), ("B", "Model B", ""), ("C", "User Goal", ""))
COVERED = (("S", "Model A", ""), ("A", "Gate", ""), ("B", "Mdl 8", ""))


@pytest.mark.parametrize(
    ("answers", "kept"), [((COVERED, BOARD), 9), ((BOARD, COVERED), 3)], ids=["first", "later"]
)
def test_a_ranking_that_a_card_covers_is_left_out_for_the_whole_ranking(answers, kept):
    provider = FakeProvider([tier_list(*rows).model_dump_json() for rows in answers])
    visuals, _ = draw_visuals(FRAMES, TEXTS, EVIDENCE, provider)
    assert [v.frame for v in visuals] == [kept]


def test_two_rankings_with_different_items_are_both_shown():
    other = tier_list(("S", "Gate", ""), ("A", "User Goal", ""))
    first = tier_list(("S", "Model A", ""), ("B", "Model B", ""))
    provider = FakeProvider([first.model_dump_json(), other.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, TEXTS, EVIDENCE, provider)
    assert [v.frame for v in visuals] == [3, 9]


def rows_table(*names: str, columns: tuple[str, ...] = (), title: str = "Finds") -> Drawing:
    rows = [[name, f"does {name}"] for name in names]
    return Drawing(kind="table", title=title, columns=list(columns), rows=rows)


SCROLL = {3: "Pruning | does\nGrafting\nHarvest", 9: "Grafting | does\nHarvest\nStorage"}


def test_a_table_that_scrolls_is_one_table_with_each_row_one_time():
    first = rows_table("Pruning", "Grafting", "Harvest", columns=("Area", "Job"))
    later = rows_table("Grafting", "Harvest", "Storage")
    provider = FakeProvider([first.model_dump_json(), later.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, SCROLL, EVIDENCE, provider)
    assert [v.frame for v in visuals] == [3]
    assert [row[0] for row in visuals[0].drawing.rows] == [
        "Pruning", "Grafting", "Harvest", "Storage"
    ]
    assert visuals[0].drawing.columns == ["Area", "Job"]


def test_two_tables_with_one_equal_row_are_both_shown():
    first = rows_table("Pruning", "Grafting", "Harvest")
    later = rows_table("Harvest", "Storage", "Market")
    texts = {3: SCROLL[3], 9: "Harvest | does\nStorage\nMarket"}
    provider = FakeProvider([first.model_dump_json(), later.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, texts, EVIDENCE, provider)
    assert [v.frame for v in visuals] == [3, 9]


def test_the_last_call_for_a_frame_holds_its_labels_and_no_speech():
    provider = FakeProvider(["not json"] * (ATTEMPTS - 1) + [diagram().model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    first, last = provider.calls[0][0], provider.calls[-1][0]
    assert "[ASR 00:01]" in first
    assert "[ASR 00:01]" not in last.split("<evidence>\n")[-1]
    assert "User Goal | Gate" in last
    assert visuals[0].drawing == diagram()


def test_two_tables_with_equal_rows_and_different_titles_are_both_shown():
    first = rows_table("Pruning", "Grafting", "Harvest", title="Tools for trees")
    later = rows_table("Grafting", "Harvest", "Storage", title="Tools for fruit")
    provider = FakeProvider([first.model_dump_json(), later.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, SCROLL, EVIDENCE, provider)
    assert [v.frame for v in visuals] == [3, 9]


WRONG = Drawing(kind="table", title="Trees", rows=[["Elm"], ["Oak"]]).model_dump_json()


@pytest.mark.parametrize("bad", ["not json", WRONG])
def test_a_frame_that_gets_none_on_the_last_try_only_is_not_shown(bad):
    provider = FakeProvider([bad] * (ATTEMPTS - 1) + [NONE])
    assert draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider) == ([], [])
    assert len(provider.calls) == ATTEMPTS


def test_a_picture_on_the_last_try_keeps_its_title_with_no_finding():
    provider = FakeProvider(["not json"] * (ATTEMPTS - 1) + [PICTURE])
    visuals, findings = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert [v.drawing for v in visuals] == [Drawing(kind="picture", title="A page")]
    assert findings == []


def test_a_comparison_with_check_marks_needs_one_call():
    rows = [["User Goal", "✓", "✗"], ["Gate", "✗", "✓"]]
    board = Drawing(kind="table", title="Compare", columns=["", "ModelA", "Model B"], rows=rows)
    provider = FakeProvider([board.model_dump_json()])
    visuals, _ = draw_visuals(FRAMES, {3: TEXTS[3]}, EVIDENCE, provider)
    assert visuals[0].drawing.rows == rows
