import pytest

from kernel.models import Evidence
from spec.fakes import BARE, ent, make_spec, term
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def pack(*lines):
    tags = [line.split("] ")[0] + "]" for line in lines]
    return Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)


def product(name, *variants, tag="[OCR f1]"):
    return ent(
        type="product", name=name, variants=list(variants), source_tag=tag, confidence="high"
    )


def grounded(evidence, *entities, **over):
    fields = {**BARE, "entities": list(entities), **over}
    return ground_spec(make_spec(**fields), evidence)[0]


def names(evidence, *entities, **over):
    return [entity.name for entity in grounded(evidence, *entities, **over).entities]


@pytest.mark.parametrize("wanted", [["C", "C++", "C#"], ["Apple TV", "Apple TV+"]])
def test_names_that_differ_by_a_sign_stay_apart(wanted):
    evidence = pack(f"[OCR f1] {' | '.join(wanted)}")
    spec = grounded(evidence, *map(product, wanted))
    assert [entity.name for entity in spec.entities] == wanted
    assert [entity.confidence for entity in spec.entities] == ["high"] * len(wanted)


def test_a_term_that_differs_from_an_entity_by_a_sign_becomes_a_concept():
    spec = names(pack("[OCR f1] C | C++"), product("C"), terms=[term("C++", tag="[OCR f1]")])
    assert spec == ["C", "C++"]


@pytest.mark.parametrize(
    ("shown", "name", "variant"),
    [
        ("Apple TV+ has it", "Apple TV+", "Apple TV"),
        ("Apple TV+ has it", "Apple TV", "Apple TV+"),
        ("The Apple TV has it", "Apple TV+", "Apple TV"),
        ("Apple TV+ Box is out", "Apple TV Box", "Apple TV+ Box"),
    ],
)
def test_the_evidence_picks_the_sign_of_a_name(shown, name, variant):
    (entity,) = grounded(pack(f"[OCR f1] {shown}"), product(name, variant)).entities
    wanted = next(text for text in (name, variant) if ("+" in text) == ("+" in shown))
    assert (entity.name, entity.variants, entity.confidence) == (wanted, [], "high")


def test_a_sign_beside_a_name_does_not_hide_the_on_screen_spelling():
    evidence = pack("[ASR 00:01] Run Kwinn 4 now", "[OCR f1] Qwen 4+")
    (entity,) = grounded(evidence, product("Kwinn 4", "Qwen 4", tag="[ASR 00:01]")).entities
    assert (entity.name, entity.variants) == ("Qwen 4", ["Kwinn 4"])


def test_the_only_spelling_that_the_evidence_holds_becomes_the_name():
    evidence = pack("[CAPTION] A new model", "[OCR f2] Qwen 3")
    (entity,) = grounded(evidence, product("Quen 3", "Qwen 3", tag="[CAPTION]")).entities
    assert (entity.name, entity.variants) == ("Qwen 3", [])
    assert (entity.source_tag, entity.confidence) == ("[OCR f2]", "high")


def test_a_name_with_no_spelling_in_the_evidence_stays():
    evidence = pack("[OCR f1] A new model")
    (entity,) = grounded(evidence, product("Quen 3", "Kwen 3")).entities
    assert (entity.name, entity.variants, entity.source_tag) == ("Quen 3", [], "[OCR f1]")


def test_an_entity_that_shares_a_spelling_with_two_others_joins_all_three():
    evidence = pack("[OCR f1] Qwen 4", "[ASR 00:01] Kwinn 4 and Quen 4", "[OCR f2] Zento Lamp")
    given = [
        product("Qwen 4"),
        product("Zento Lamp", tag="[OCR f2]"),
        product("Kwinn 4", tag="[ASR 00:01]"),
        product("Quen 4", "Kwinn 4", "Qwen 4", tag="[ASR 00:01]"),
    ]
    spec = grounded(evidence, *given)
    assert [(entity.name, set(entity.variants)) for entity in spec.entities] == [
        ("Qwen 4", {"Kwinn 4", "Quen 4"}),
        ("Zento Lamp", set()),
    ]


def test_two_unicode_forms_of_one_name_become_one_entity():
    evidence = pack("[OCR f1] Malm\u00f6 Lamp")
    assert names(evidence, product("Malm\u00f6 Lamp"), product("Malmo\u0308 Lamp")) == [
        "Malm\u00f6 Lamp"
    ]


@pytest.mark.parametrize("wanted", [["Kavo 1.5", "Kavo 15"], ["Model 3.5", "Model 35"]])
def test_names_that_differ_by_a_decimal_mark_stay_apart(wanted):
    evidence = pack(f"[OCR f1] {' | '.join(wanted)}")
    assert names(evidence, *map(product, wanted)) == wanted


def test_a_decimal_point_and_a_decimal_comma_are_one_name():
    evidence = pack("[OCR f1] Kavo 1.5", "[CAPTION] Kavo 1,5")
    comma = product("Kavo 1,5", tag="[CAPTION]")
    assert names(evidence, product("Kavo 1.5"), comma) == ["Kavo 1.5"]
