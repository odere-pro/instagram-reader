import pytest

from kernel.models import Box, Drawing, Insight
from visuals.check import checked, without_rankings
from visuals.fakes import EVIDENCE, arrow, box, diagram, tier_list

pytestmark = pytest.mark.req("RS-36")


def test_tiers_stand_in_the_order_of_the_ranks():
    drawing, _ = checked(tier_list(("b", "Model B", ""), ("S", "Model A", "")), EVIDENCE)
    assert [(t.tier, t.item) for t in drawing.tiers] == [("S", "Model A"), ("B", "Model B")]


def test_a_reason_that_the_evidence_does_not_hold_is_removed_with_a_finding():
    made = tier_list(
        ("S", "Model A", "Fastest of the group"), ("B", "Model B", "Wins every benchmark easily")
    )
    drawing, findings = checked(made, EVIDENCE)
    assert [t.reason for t in drawing.tiers] == ["Fastest of the group", ""]
    assert findings == ["Removed the reason of 'Model B': the evidence does not hold it"]


def test_a_reason_with_an_unknown_number_is_removed():
    drawing, findings = checked(tier_list(("B", "Model B", "It costs 9 dollars")), EVIDENCE)
    assert drawing.tiers[0].reason == ""
    assert len(findings) == 1


def test_a_name_that_the_evidence_does_not_hold_stays_with_a_finding():
    drawing, findings = checked(tier_list(("S", "Zebra", "")), EVIDENCE)
    assert drawing.tiers[0].item == "Zebra"
    assert findings == ["The evidence does not hold the name 'Zebra' of the infographic 'Models'"]


def test_an_arrow_to_no_box_is_dropped_with_a_finding():
    made = diagram(arrows=[arrow("User Goal", "Gate"), arrow("Gate", "every stage")])
    drawing, findings = checked(made, EVIDENCE)
    assert drawing.arrows == [arrow("User Goal", "Gate")]
    assert findings == [
        "Dropped the arrow 'Gate' to 'every stage': the infographic has no such box"
    ]


def test_a_repeated_box_and_a_repeated_arrow_are_shown_one_time():
    made = diagram(
        boxes=[box("User Goal"), box("Gate"), box("gate")],
        arrows=[arrow("User Goal", "gate"), arrow("user goal", "Gate")],
    )
    drawing, _ = checked(made, EVIDENCE)
    assert [b.name for b in drawing.boxes] == ["User Goal", "Gate"]
    assert drawing.arrows == [arrow("User Goal", "Gate")]


def test_a_table_gets_equal_rows_and_loses_blank_columns():
    made = Drawing(
        kind="chart", title="Pipeline", columns=["Stage", "Time"],
        rows=[["Build", "1 min", ""], ["Docs"], ["?", " "]],
    )
    drawing, _ = checked(made, EVIDENCE)
    assert drawing.columns == ["Stage", "Time"]
    assert drawing.rows == [["Build", "1 min"], ["Docs", ""]]


def test_a_header_that_repeats_the_rows_is_removed():
    made = Drawing(
        kind="table", title="Recap", columns=["01", "Build", "02", "Docs"],
        rows=[["01", "Build"], ["02", "Docs"]],
    )
    drawing, _ = checked(made, EVIDENCE)
    assert drawing.columns == ["", ""]


@pytest.mark.parametrize(
    "empty",
    [
        Drawing(kind="none", title="A person"),
        Drawing(kind="table", title="Cards", columns=["01"], rows=[["?"], ["?"]]),
        Drawing(kind="tier_list", title="Models"),
        Drawing(kind="diagram", title="One box", boxes=[box("Gate")]),
    ],
)
def test_a_drawing_with_no_content_is_no_infographic(empty):
    assert checked(empty, EVIDENCE) == (None, [])


def ranking(point: str, *details: str) -> Insight:
    return Insight(kind="comparison", point=point, details=list(details), source_tag="[OCR f3]")


def test_the_tier_table_replaces_each_ranking_insight():
    rows = [ranking("Speed", "S tier: (empty)", "A tier: Model A"), ranking("Price", "low", "high")]
    kept, findings = without_rankings(rows, [tier_list(("S", "Model A", ""))])
    assert [insight.point for insight in kept] == ["Price"]
    assert findings == ["Dropped the insight 'Speed': the tier table shows this ranking"]
    assert without_rankings(rows, [diagram()]) == (rows, [])


def test_a_word_for_nothing_is_an_empty_field():
    made = diagram(
        boxes=[
            box("User Goal", number="none", detail="None", items=["n/a"], group="none"),
            box("Gate", number="2", items=["Docs", "none"], group="Tools"),
        ],
        arrows=[arrow("User Goal", "Gate", "none")],
    )
    drawing, _ = checked(made, EVIDENCE)
    assert drawing.boxes == [
        box("User Goal"),
        box("Gate", number="2", items=["Docs"], group="Tools"),
    ]
    assert drawing.arrows == [arrow("User Goal", "Gate")]


def test_a_reason_that_says_nothing_is_empty_with_no_finding():
    drawing, findings = checked(tier_list(("S", "Model A", "none")), EVIDENCE)
    assert drawing.tiers[0].reason == ""
    assert findings == []


def test_names_that_differ_by_a_symbol_are_different_items():
    made = tier_list(("S", "C", ""), ("A", "C++", ""), ("B", "C#", ""), ("C", "v3.5", ""),
                     ("D", "v35", ""))
    drawing, _ = checked(made, EVIDENCE)
    assert [t.item for t in drawing.tiers] == ["C", "C++", "C#", "v3.5", "v35"]


def test_an_item_with_two_tiers_keeps_the_first_with_a_finding():
    made = tier_list(("S", "Model A", ""), ("B", "model a", ""), ("S", "Model A", ""))
    drawing, findings = checked(made, EVIDENCE)
    assert [(t.tier, t.item) for t in drawing.tiers] == [("S", "Model A")]
    assert findings == ["Dropped a second row of 'model a' with the tier 'B'"]


def test_two_boxes_with_one_name_and_different_text_give_a_finding():
    made = diagram(boxes=[box("User Goal"), box("Gate", detail="plans"),
                          box("Gate", detail="writes")])
    drawing, findings = checked(made, EVIDENCE)
    assert [b.detail for b in drawing.boxes] == ["", "plans"]
    assert findings == ["Dropped a second box with the name 'Gate'"]


def test_a_tier_with_a_sign_or_the_word_tier_has_its_place():
    names = ["F", "B tier", "A+", "?", "S-Tier", "a-", "A", "S+", "Tier C"]
    made = tier_list(*((tier, f"Model {place}", "") for place, tier in enumerate(names)))
    drawing, _ = checked(made, EVIDENCE)
    assert [t.tier for t in drawing.tiers] == [
        "S+", "S", "A+", "A", "A-", "B", "C", "F", "?"
    ]


def test_an_empty_column_is_dropped_with_a_finding_and_the_header_stays():
    made = Drawing(kind="table", title="Prices", columns=["Model", "Price", "Free tier"],
                   rows=[["Model A", "5"], ["Model B", "1"]])
    drawing, findings = checked(made, EVIDENCE)
    assert drawing.columns == ["Model", "Price"]
    assert drawing.rows == [["Model A", "5"], ["Model B", "1"]]
    assert "Dropped the empty column 'Free tier' of the infographic 'Prices'" in findings


def test_a_title_that_says_nothing_is_empty_and_a_title_is_one_line():
    assert checked(diagram(title="n/a"), EVIDENCE)[0].title == ""
    assert checked(diagram(title="Gate\n\n# Big"), EVIDENCE)[0].title == "Gate # Big"


def test_an_insight_that_is_no_copy_of_the_ranking_stays():
    options = ranking("Options", "A: use RAG", "B: fine-tune the model", "Budget: 200 dollars")
    other = ranking("Other", "S tier: Model Z", "A tier: Model Y")
    drawings = [tier_list(("S", "Model A", ""), ("A", "Model B", ""))]
    assert without_rankings([options, other], drawings) == ([options, other], [])


def test_a_ranking_with_a_misheard_name_is_still_a_copy():
    heard = ranking("Heard", "S: Model A", "A: Moddle Be, Model C", "B: (empty)", "C: Modal D")
    table = tier_list(("S", "Model A", ""), ("A", "Model B", ""), ("A", "Model C", ""),
                      ("C", "Maker Model D", ""))
    assert without_rankings([heard], [table])[0] == []


def test_a_table_that_is_too_wide_for_a_phone_is_no_table():
    wide = Drawing(kind="table", title="App", rows=[[f"Label {n}" for n in range(9)]])
    assert checked(wide, EVIDENCE) == (None, [])


def test_a_table_loses_a_logo_column_and_a_repeated_column():
    made = Drawing(kind="table", title="Models", columns=["Model", "Logo", "Icon"],
                   rows=[["Model A", "Blue", ""], ["Model B", "Red", ""]])
    drawing, _ = checked(made, EVIDENCE)
    assert drawing.columns == ["Model"]
    assert drawing.rows == [["Model A"], ["Model B"]]
    twice = Drawing(kind="table", title="Sizes", rows=[["1 min", "5", "5"], ["", "1", "1"]])
    assert checked(twice, EVIDENCE)[0].rows == [["1 min", "5"], ["", "1"]]


def test_a_box_that_names_a_group_replaces_the_group():
    made = diagram(boxes=[box("Tools"), box("Gate", group="Tools"), box("Docs", group="GOAL")])
    drawing, _ = checked(made, EVIDENCE)
    assert [b.group for b in drawing.boxes] == ["", "", "GOAL"]


def test_a_ranking_with_each_maker_misheard_is_still_a_copy():
    heard = ranking("Heard", "A: Quinn 3.8 Flash, DeepSeq 4.1 Flash", "D: Quinn 3.5 9B")
    table = tier_list(("A", "Qwen3.8 Flash", ""), ("A", "DeepSeek V4.1 Flash", ""),
                      ("D", "Qwen3.5 9B", ""))
    assert without_rankings([heard], [table])[0] == []


def test_a_picture_keeps_its_title_only():
    made = Drawing(kind="picture", title="An app", rows=[["Start", "Stop"]])
    assert checked(made, EVIDENCE) == (Drawing(kind="picture", title="An app"), [])


def test_a_table_with_few_filled_cells_is_no_table():
    made = Drawing(kind="table", title="App", rows=[["a", "b", "c"], ["", "1", ""], ["", "", "2"]])
    assert checked(made, EVIDENCE)[0] is not None
    sparse = Drawing(kind="table", title="App", rows=[["", "1", ""], ["2", "", ""], ["", "", "3"]])
    assert checked(sparse, EVIDENCE) == (None, [])


def test_an_arrow_from_a_box_to_itself_is_dropped_when_it_has_no_label():
    loops = [arrow("User Goal", "User Goal"), arrow("Gate", "Gate", "retry")]
    drawing, findings = checked(diagram(arrows=loops), EVIDENCE)
    assert drawing.arrows == [loops[1]]
    assert findings == ["Dropped the arrow of 'User Goal' to itself"]


def test_boxes_that_no_arrow_and_no_group_joins_are_a_table():
    boxes = [box("User Goal", number="1", detail="Docs"), box("Gate", number="2", items=["Tools"])]
    drawing, _ = checked(diagram(boxes=boxes, arrows=[]), EVIDENCE)
    assert drawing.kind == "table"
    assert drawing.rows == [["1", "User Goal", "Docs"], ["2", "Gate", "Tools"]]
    assert drawing.boxes == []


def test_boxes_in_a_group_stay_a_diagram():
    assert checked(diagram(arrows=[]), EVIDENCE)[0].kind == "diagram"


@pytest.mark.parametrize(
    "rows",
    [[], [["", ""]], [["Docs"], ["Tools"]], [["Docs", ""], ["Tools", ""], ["Build", "1 min"]]],
)
def test_a_chart_with_no_number_at_most_points_is_a_picture(rows):
    chart = Drawing(kind="chart", title="Views", columns=["Docs", "Tools"], rows=rows)
    assert checked(chart, EVIDENCE) == (Drawing(kind="picture", title="Views"), [])


def test_a_chart_with_its_numbers_keeps_them():
    chart = Drawing(kind="chart", title="Times", rows=[["Build", "1 min"], ["Docs", "5"]])
    assert checked(chart, EVIDENCE)[0].rows == chart.rows


def test_a_diagram_with_one_box_gets_its_other_boxes_from_its_arrows():
    made = Drawing(
        kind="diagram", title="Map", boxes=[Box(name="Docs", group="Map")],
        arrows=[arrow("Docs", "Tools"), arrow("docs", "Gate")],
    )
    drawing, _ = checked(made, EVIDENCE)
    assert [box.name for box in drawing.boxes] == ["Docs", "Tools", "Gate"]
    assert [(a.start, a.end) for a in drawing.arrows] == [("Docs", "Tools"), ("Docs", "Gate")]


def test_a_diagram_with_one_box_and_no_arrow_is_no_drawing():
    made = Drawing(kind="diagram", title="Map", boxes=[Box(name="Docs")])
    assert checked(made, EVIDENCE) == (None, [])


def test_a_chart_row_that_repeats_the_header_holds_no_number():
    dates = ["", "Nov 2025", "Mar 2026"]
    chart = Drawing(kind="chart", title="Views", columns=dates, rows=[dates])
    assert checked(chart, EVIDENCE) == (Drawing(kind="picture", title="Views"), [])


def test_a_ranked_item_that_is_a_number_only_is_dropped():
    drawing, _ = checked(tier_list(("S", "Model A", ""), ("A", "7", "")), EVIDENCE)
    assert [t.item for t in drawing.tiers] == ["Model A"]


@pytest.mark.parametrize(
    ("columns", "row"),
    [(["Model", "Time"], ["Model A", "1 min"]), ([], ["Model A"]), ([], ["Gate", "Docs", "Tools"])],
)
def test_a_table_with_one_row_is_a_picture(columns, row):
    made = Drawing(kind="table", title="One fact", columns=columns, rows=[row])
    drawing, _ = checked(made, EVIDENCE)
    assert (drawing.kind, drawing.rows) == ("picture", [])


def test_a_name_with_a_number_that_the_evidence_writes_in_another_way_gives_a_finding():
    evidence = EVIDENCE.model_copy(update={"text": "[OCR f3] Gate 4.5 ms | Docs 1,000 | Tools 15"})
    made = Drawing(kind="table", title="Times", rows=[["Gate", "45 ms"], ["Docs", "1000"],
                                                      ["Gate", "4.5 ms"], ["Tools", "5"]])
    drawing, findings = checked(made, evidence)
    assert drawing.rows == made.rows
    assert findings == [
        f"The evidence does not hold the name '{name}' of the infographic 'Times'"
        for name in ("45 ms", "5")
    ]


@pytest.mark.parametrize("marks", [("✓", "✗"), ("✅", "❌"), ("✔️", "✖️"), ("yes", "no")])
def test_a_comparison_with_check_marks_is_a_table(marks):
    yes, no = marks
    rows = [["Docs", yes, no], ["Tools", no, yes], ["Build", yes, yes]]
    made = Drawing(kind="table", title="Compare", columns=["", "Model A", "Model B"], rows=rows)
    drawing, _ = checked(made, EVIDENCE)
    assert (drawing.kind, drawing.rows) == ("table", rows)


def test_a_mark_adds_no_finding():
    made = Drawing(kind="table", title="Compare", rows=[["Docs", "✓"], ["Tools", "✗"]])
    assert checked(made, EVIDENCE)[1] == []


def test_a_ranking_that_shares_no_item_with_the_tier_table_stays():
    other = ranking("Other", "S tier: Elm 4 Flash Pro", "A tier: Oak 4 Flash Pro", "B tier: Ash 5")
    table = tier_list(("S", "Yew 4 Flash Pro", ""), ("A", "Fir 5", ""))
    assert without_rankings([other], [table]) == ([other], [])


def test_a_ranking_stays_when_less_than_half_of_its_tiers_share_an_item():
    rows = [("S", "Model A", ""), ("A", "Gate", "")]
    one = ranking("One", "S: Model A", "A: Rake", "B: Hoe")
    two = ranking("Two", "S: Model A", "A: the Gate and Rake", "B: Hoe")
    assert without_rankings([one, two], [tier_list(*rows)])[0] == [one]


RANKED = [
    ("S+ tier: Gate", "S+"), ("Tier S: Gate", "S"), ("A+ tier: Gate", "A+"), ("S-Tier: Gate", "S"),
    ("tier-b : Gate", "B"), ("A-: Gate", "A-"), ("C: Gate", "C"), ("A+tier: Gate", "A+"),
]


@pytest.mark.parametrize(("detail", "tier"), RANKED)
def test_each_form_of_a_tier_is_a_ranking_and_a_tier(detail, tier):
    table = tier_list((detail.split(":")[0], "Gate", ""))
    assert checked(table, EVIDENCE)[0].tiers[0].tier == tier
    assert without_rankings([ranking("Tools", detail, "F tier: Gate")], [table])[0] == []


@pytest.mark.parametrize("detail", ["Stage: Gate", "Best: Gate", "Tier: Gate", "G tier: Gate"])
def test_a_line_with_no_tier_letter_is_no_ranking(detail):
    rows = [ranking("Tools", detail, "S tier: Gate")]
    assert without_rankings(rows, [tier_list(("S", "Gate", ""))])[0] == rows
