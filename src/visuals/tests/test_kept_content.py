import json
from itertools import pairwise
from pathlib import Path

import pytest

from kernel.models import Drawing, Evidence
from visuals.draw import draw_visuals
from visuals.fakes import EVIDENCE, FakeProvider, arrow, box, diagram, tier_list
from visuals.repeat import continues, joined

pytestmark = pytest.mark.req("RS-36")

FRAMES = [Path(f"frame_{number}.jpg") for number in range(1, 10)]
TEXTS = {3: "User Goal | Gate\nModelA | Model B", 9: "Gate | User Goal\nModel B | ModelA"}
REASON = "fastest of the group"


def drawn(*drawings: Drawing, texts=TEXTS):
    provider = FakeProvider([drawing.model_dump_json() for drawing in drawings])
    return draw_visuals(FRAMES, texts, EVIDENCE, provider)[0]


def test_a_fuller_ranking_keeps_the_reason_of_the_earlier_one():
    first = tier_list(("S", "Model A", REASON))
    later = tier_list(("S", "Model A", ""), ("B", "Model B", ""))
    visuals = drawn(first, later)
    assert [v.frame for v in visuals] == [9]
    assert [(t.item, t.reason) for t in visuals[0].drawing.tiers] == [
        ("Model A", REASON),
        ("Model B", ""),
    ]


def test_a_reason_of_the_later_ranking_wins():
    first = tier_list(("S", "Model A", REASON))
    later = tier_list(("S", "Model A", "an S tier"), ("B", "Model B", ""))
    assert drawn(first, later)[0].drawing.tiers[0].reason == "an S tier"


def test_a_reason_of_another_tier_is_not_carried():
    first = tier_list(("S", "Model A", REASON), ("B", "Model B", ""))
    later = tier_list(("A", "Model A", ""), ("B", "Model B", ""))
    reasons = {(t.tier, t.reason) for v in drawn(first, later) for t in v.drawing.tiers}
    assert ("A", REASON) not in reasons


def test_a_fuller_diagram_keeps_the_label_and_the_detail_of_the_earlier_one():
    first = diagram(
        boxes=[box("User Goal", detail="Docs"), box("Gate")],
        arrows=[arrow("User Goal", "Gate", "Build")],
    )
    later = diagram(
        boxes=[box("User Goal"), box("Gate"), box("Model B")],
        arrows=[arrow("User Goal", "Gate"), arrow("User Goal", "Model B")],
    )
    visuals = drawn(first, later)
    assert [v.frame for v in visuals] == [9]
    made = visuals[0].drawing
    assert [a.label for a in made.arrows] == ["Build", ""]
    assert made.boxes[0].detail == "Docs"


def table(*rows) -> Drawing:
    return Drawing(kind="table", title="Models", rows=[list(row) for row in rows])


def test_a_new_row_whose_name_starts_with_an_earlier_name_stays():
    first = table(("Qwen", "9 GB"), ("Phi", "3 GB"), ("Gemma", "4 GB"), ("Llama", "8 GB"))
    later = table(
        ("Gemma", "4 GB"), ("Llama", "8 GB"), ("Mistral", "7 GB"), ("Qwen Coder", "30 GB")
    )
    assert continues(first, later)
    assert joined(first, later).rows == [*first.rows, ["Mistral", "7 GB"], ["Qwen Coder", "30 GB"]]


def test_a_row_with_a_cut_name_and_the_same_cells_is_no_new_row():
    first = table(("Citations", "3 GB"), ("Gemma", "4 GB"), ("Llama", "8 GB"))
    later = table(("Citation", "3 GB"), ("Gemma", "4 GB"), ("Mistral", "7 GB"))
    assert joined(first, later).rows == [*first.rows, ["Mistral", "7 GB"]]


def test_a_chain_that_is_no_list_either_keeps_its_screenshot():
    names = [f"Stage {letter}" for letter in "ABCDEFGHIJKL"]
    boxes = [box(name) for name in names]
    boxes[0] = box(names[0], number="1", detail="Docs")
    chain = diagram(
        boxes=boxes, arrows=[arrow(a, b) for a, b in pairwise(names)]
    )
    text = " | ".join(names)
    evidence = Evidence(text=f"<evidence>\n[OCR f3] {text} | Docs | 1\n</evidence>", tags=[])
    rows = [{"start": a.start, "end": a.end, "line": "no"} for a in chain.arrows]
    provider = FakeProvider([chain.model_dump_json(), json.dumps({"answers": rows})])
    visuals, findings = draw_visuals(FRAMES, {3: text}, evidence, provider)
    assert [(v.frame, v.drawing.kind, v.drawing.title) for v in visuals] == [
        (3, "picture", "The gate")
    ]
    assert findings == ["Dropped the arrows of the list 'The gate': the frame shows no line"]
