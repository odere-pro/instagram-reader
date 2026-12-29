import pytest

pytest.importorskip("devkit_evals.runner")

from evals.fakes import case, hits, spec_json
from evals.matching import best_pairs, unmatched
from evals.scorers import score
from evals.support import claim_supported
from evals.tests.test_visual_eval import BY_ID, shown
from evals.visual_eval import report
from evals.visual_eval import score as visual_score
from kernel.models import Claim, Drawing

pytestmark = pytest.mark.req("RS-15")


def entity(name: str, kind: str = "product") -> dict:
    return {"type": kind, "name": name, "source_tag": "[CAPTION]", "confidence": "high"}


def holds(want: str, name: str) -> bool:
    return want in name


@pytest.mark.parametrize(
    ("wanted", "given", "lost"),
    [
        (["lamp", "zento"], ["zento lamp"], ["zento"]),
        (["lamp", "zento"], ["zento lamp", "lamp"], []),
        (["a", "a"], ["a"], ["a"]),
        ([], ["a"], []),
        (["a"], [], ["a"]),
    ],
)
def test_one_given_item_answers_one_wanted_item(wanted, given, lost) -> None:
    assert unmatched(wanted, given, holds) == lost


def test_one_entity_with_two_names_is_one_hit() -> None:
    both = [{"type": "product", "name": "Zento"}, {"type": "product", "name": "Lumora"}]
    result = score(case(entities=both), spec_json(entities=[entity("Zento Lumora")]))
    assert hits(result, "entity_recall") == (1, 2)


def test_an_entity_with_the_wrong_type_is_a_miss() -> None:
    result = score(case(), spec_json(entities=[entity("Zento Lamp", "person")]))
    assert hits(result, "entity_recall") == (0, 1)


def test_one_detail_that_lists_every_item_is_one_hit() -> None:
    groups = [{"point": "Coding", "items": ["Zento Lamp", "Orbix Kettle"]}]
    made = {
        "kind": "mapping",
        "point": "Coding",
        "details": ["Zento Lamp, Orbix Kettle"],
        "source_tag": "[CAPTION]",
    }
    result = score(case(insights=groups), spec_json(insights=[made]))
    assert hits(result, "insight_recall") == (1, 2)


def test_two_insights_with_one_point_answer_one_group() -> None:
    groups = [{"point": "tools", "items": ["a1", "b2"]}]
    parts = [("Tools one", "a1"), ("Tools two", "b2")]
    made = [
        {"kind": "mapping", "point": point, "details": [item], "source_tag": "[CAPTION]"}
        for point, item in parts
    ]
    result = score(case(insights=groups), spec_json(insights=made))
    assert hits(result, "insight_recall") == (2, 2)


@pytest.mark.parametrize(("wanted", "value"), [(["30", "30"], "30"), (["10", "20"], "10-20")])
def test_one_fact_answers_one_expected_fact(wanted: list[str], value: str) -> None:
    given = {"name": "x", "value": value, "unit": "", "kind": "number", "source_tag": "[CAPTION]"}
    result = score(case(facts=wanted), spec_json(facts=[given]))
    assert hits(result, "fact_recall") == (1, 2)


def test_one_insight_that_names_two_groups_answers_one_group() -> None:
    groups = [{"point": "Coding", "items": ["Zento"]}, {"point": "Music", "items": ["Orbix"]}]
    made = {
        "kind": "mapping",
        "point": "Coding and music",
        "details": ["Zento", "Orbix"],
        "source_tag": "[CAPTION]",
    }
    result = score(case(insights=groups), spec_json(insights=[made]))
    assert hits(result, "insight_recall") == (1, 2)


@pytest.mark.parametrize(
    ("worth", "pairs"),
    [([[3, 2], [3, 0]], {0: 1, 1: 0}), ([[1], [2]], {1: 0}), ([], {}), ([[]], {}), ([[0]], {})],
)
def test_the_best_pairs_give_the_most_items(worth, pairs) -> None:
    assert best_pairs(worth) == pairs


def test_one_stage_that_names_two_stages_is_one_hit() -> None:
    flow = {"stages": ["Router", "Worker"], "links": []}
    stage = {"name": "Router and Worker", "role": "", "source_tag": "[CAPTION]"}
    assert hits(score(case(flow=flow), spec_json(flow=[stage])), "flow_recall") == (1, 2)


@pytest.mark.parametrize(
    ("text", "held"),
    [
        ("The Zento Lamp from Lumora", True),
        ("Lumora cures cancer within three weeks", False),
        ("Meet Zento doctors worldwide recommend daily treatments", False),
    ],
)
def test_a_claim_needs_half_of_its_words_in_the_evidence(text: str, held: bool) -> None:
    claim = Claim(
        claim=text,
        source_tag="[CAPTION]",
        how_to_verify="x",
        metric="",
        baseline="",
        pass_threshold="",
    )
    assert claim_supported(claim, "[CAPTION] Meet the Zento Lamp by Lumora", True) is held


@pytest.mark.req("RS-36")
def test_a_table_with_two_swapped_cells_is_a_miss() -> None:
    table = next(c for c in BY_ID.values() if c.drawing and c.drawing.kind == "table")
    assert isinstance(table.drawing, Drawing)
    rows = [list(row) for row in table.drawing.rows]
    rows[0][-1], rows[1][-1] = rows[1][-1], rows[0][-1]
    result = visual_score(table, shown(table.drawing.model_copy(update={"rows": rows})))
    assert result.names[0] == result.names[1]
    assert result.invented_cells and any(miss.startswith("cell: ") for miss in result.misses)
    assert any(line.startswith("invented_cells: ") for line in report([("x", result)]))
