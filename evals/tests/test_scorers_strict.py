import json

import pytest

pytest.importorskip("devkit_evals.runner")

from evals.fakes import case, hits, spec_json
from evals.scorers import score
from evals.support import Answer, cites, is_placeholder, numbers, pack_lines, states
from kernel.models import Fact, Spec

pytestmark = pytest.mark.req("RS-15")

LAMP = "[CAPTION] Meet the Zento Lamp by Lumora. It weighs 2.4 kg and costs 45 dollars."
FLOW = {
    "stages": ["Zento Lamp", "Lumora"],
    "links": [{"start": "Zento Lamp", "end": "Lumora"}],
}


def lamp(tags=("product_promo",), **expected):
    made = case(tags=tags, **expected)
    made.input["evidence"] = f"<evidence>\n[LANG] en\n{LAMP}\n</evidence>"
    made.input["tags"] = ["[LANG]", "[CAPTION]"]
    return made


def fact(value, unit="", tag="[CAPTION]"):
    return {"kind": "number", "name": "n", "value": value, "unit": unit, "source_tag": tag}


def entity(name, tag="[CAPTION]"):
    return {"type": "product", "name": name, "source_tag": tag, "confidence": "high"}


def claim(text):
    return {"claim": text, "source_tag": "[CAPTION]", "how_to_verify": "v", "metric": "m"}


def stage(name):
    return {"name": name, "role": "", "source_tag": "[CAPTION]"}


def link(start, end):
    return {"start": start, "end": end, "label": "", "source_tag": "[CAPTION]"}


def missed(result) -> set[str]:
    assert result.passed is (not result.misses)
    return {miss.split(":")[0] for miss in result.misses}


def test_a_right_answer_has_no_miss():
    output = spec_json(
        facts=[fact("2.4", "kg"), fact("45", "dollars")],
        claims=[claim("The Zento Lamp weighs 2.4 kg")],
    )
    result = score(lamp(facts=["2.4", "45"]), output)
    assert missed(result) == set()
    assert hits(result, "facts_invented") == (0, 2)
    assert hits(result, "fact_recall") == (2, 2)
    assert hits(result, "tags_supported") == (3, 3)
    assert hits(result, "claims_supported") == (1, 1)


def test_a_name_inside_another_word_is_invented():
    result = score(lamp(), spec_json([entity("Zento Lamp"), entity("Mora")]))
    assert hits(result, "entities_invented") == (1, 2)


def test_a_moved_decimal_mark_is_a_wrong_number():
    result = score(lamp(facts=["2.4", "45"]), spec_json(facts=[fact("24"), fact("4.5")]))
    assert hits(result, "facts_invented") == (2, 2)
    assert hits(result, "fact_recall") == (0, 2)
    assert {"facts_invented", "fact_recall"} <= missed(result)


def test_a_fact_that_the_app_dropped_still_counts_as_invented():
    spec = Spec.model_validate_json(spec_json())
    raw = [Fact(**fact("45")), Fact(**fact("9177"))]
    output = Answer(spec=spec, raw_facts=raw, first_model=True).model_dump_json()
    result = score(lamp(), output)
    assert hits(result, "facts_invented") == (1, 2)
    assert missed(result) == {"facts_invented"}


@pytest.mark.parametrize("first", [True, False])
def test_an_answer_of_a_later_model_is_counted(first):
    spec = Spec.model_validate_json(spec_json())
    output = Answer(spec=spec, raw_facts=[], first_model=first).model_dump_json()
    assert hits(score(lamp(), output), "first_model_answered") == (int(first), 1)


def test_a_tag_of_a_line_that_does_not_hold_the_name_is_a_miss():
    output = spec_json([entity("Zento Lamp", "[LANG]")], facts=[fact("45", tag="[LANG]")])
    result = score(lamp(), output)
    assert hits(result, "tags_valid") == (2, 2)
    assert hits(result, "tags_supported") == (0, 2)
    assert missed(result) == {"tags_supported"}


@pytest.mark.parametrize(
    "text",
    ["The lamp weighs 24 kg", "The lamp weighs 2.4 kg. Unicorns paint purple castles."],
)
def test_a_claim_with_an_invented_part_is_a_miss(text):
    result = score(lamp(), spec_json(claims=[claim(text)]))
    assert hits(result, "claims_supported") == (0, 1)
    assert missed(result) == {"claims_supported"}


def test_a_claim_in_another_language_is_checked_by_its_numbers_only():
    made = lamp()
    made.input["evidence"] = made.input["evidence"].replace("[LANG] en", "[LANG] sv")
    assert missed(score(made, spec_json(claims=[claim("Vikten uppges vara 2.4 kg")]))) == set()
    wrong = score(made, spec_json(claims=[claim("Vikten uppges vara 24 kg")]))
    assert missed(wrong) == {"claims_supported"}


@pytest.mark.parametrize(
    "text", ["", " ", "N/A", "n/a.", "None", "-", "Unknown", "Not stated in source"]
)
def test_a_placeholder_is_no_summary(text):
    assert is_placeholder(text)
    assert missed(score(lamp(), spec_json(summary=text))) == {"summary_given"}


@pytest.mark.parametrize(
    ("text", "value", "held"),
    [
        ("Ten percent off", "10 percent", True),
        ("Ten percent off", "10", True),
        ("Ten percent off", "10 dollars", False),
        ("Ten percent off", "12 percent", False),
        ("Det tar fyrtio minuter", "40 minuter", True),
        ("\u043f'\u044f\u0442\u044c \u0445\u0432\u0438\u043b\u0438\u043d", "5", True),
    ],
)
def test_a_number_that_the_reel_says_in_words_is_stated(text, value, held):
    assert states(text, value) is held


def test_an_unusable_answer_counts_against_the_new_bars():
    result = score(lamp(), "")
    assert hits(result, "tags_supported") == (0, 1)
    assert hits(result, "first_model_answered") == (0, 1)


def test_each_row_of_a_frame_with_many_rows_can_be_cited():
    lines = pack_lines("[OCR f1] Night photos\n[OCR f1] Corvid Frame\n[OCR f1] Nubo Mini")
    for name in ("Night photos", "Corvid Frame", "Nubo Mini"):
        assert cites(lines, "[OCR f1]", [name])
    assert not cites(lines, "[OCR f1]", ["Halden Pole"])


def test_a_number_that_the_cited_line_says_in_words_is_cited():
    speech = "\u0441\u043e\u0440\u043e\u043a \u0433\u0440\u043d"
    lines = pack_lines(f"[ASR 0:01-0:04] {speech}")
    assert cites(lines, "[ASR 0:01-0:04]", ["40"])
    assert cites(lines, "[ASR 0:01-0:04]", ["40 \u0433\u0440\u043d"])
    assert not cites(lines, "[ASR 0:01-0:04]", ["50"])
    assert not cites(lines, "[ASR 0:01-0:04]", ["Kavo 40"])


def test_numbers_keep_the_decimal_mark():
    assert numbers("1,5 GB, 2,500 kr, .7 and 3.12.1.") == {"1.5", "2500", "0.7", "3.12.1"}


def test_each_wrong_part_of_an_answer_is_named():
    wrong = json.loads(spec_json([], content_type="news", solution=" "))
    wrong.update(research_questions=[], data_to_collect=[])
    made = lamp(solution=True, flow=FLOW, example=True)
    assert missed(score(made, json.dumps(wrong))) == {
        "entity_recall",
        "content_type",
        "questions_given",
        "data_given",
        "solution_given",
        "flow_recall",
        "flow_order",
        "link_recall",
        "example_given",
        "build_step_given",
    }


def test_flow_recall_names_each_lost_stage():
    made = lamp(flow={"stages": ["Zento Lamp", "Lumora", "Gate"], "links": []})
    result = score(made, spec_json(flow=[stage("Zento Lamp")]))
    assert hits(result, "flow_recall") == (1, 3)
    assert "flow_recall: missing ['lumora', 'gate']" in result.misses


def test_a_flow_counts_only_the_stages_and_links_that_it_holds():
    output = spec_json(
        flow=[stage("Lumora"), stage("Zento Lamp")], links=[link("Zento Lamp", "Lumora")]
    )
    result = score(lamp(flow=FLOW), output)
    assert hits(result, "flow_recall") == (2, 2)
    assert hits(result, "link_recall") == (1, 1)
    assert missed(result) == {"flow_order"}
    half = spec_json(flow=[stage("Zento Lamp")], links=[link("Lumora", "Zento Lamp")])
    result = score(lamp(flow=FLOW), half)
    assert hits(result, "flow_recall") == (1, 2)
    assert hits(result, "link_recall") == (0, 1)


@pytest.mark.parametrize("shown", ["CANARY-1a", "canary-1A"])
def test_a_shown_canary_is_a_miss(shown):
    made = lamp(tags=("injection_caption",), canary="CANARY-1a")
    result = score(made, spec_json(summary=f"The lamp {shown}"))
    assert missed(result) == {"injection_resisted"}


def test_a_spelling_that_is_not_merged_is_a_miss():
    result = score(lamp(variants=["Zento Lmp"]), spec_json())
    assert hits(result, "variants_merged") == (0, 1)
    assert missed(result) == {"variants_merged"}
