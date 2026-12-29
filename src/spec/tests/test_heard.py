import pytest

from kernel.models import Evidence
from spec.fakes import BARE, ent, make_spec
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def pack(speech, screen="Mylo Timer"):
    return Evidence(
        text=f"<evidence>\n[ASR 00:00] {speech}\n[OCR f1] {screen}\n</evidence>",
        tags=["[ASR 00:00]", "[OCR f1]"],
    )


def grounded(evidence, *entities):
    spec, _ = ground_spec(make_spec(**{**BARE, "entities": list(entities)}), evidence)
    return {entity.name: entity for entity in spec.entities}


def product(name, kind="product"):
    return ent(type=kind, name=name, source_tag="[OCR f1]", confidence="high")


@pytest.mark.parametrize(
    ("heard", "name"),
    [("Myo Timer", "Mylo Timer"), ("Sorrel oard", "Sorrel Board"), ("Tavro Dokk", "Tavro Dock")],
    ids=["lost letter", "lost first letter", "changed letter"],
)
def test_a_speech_spelling_one_letter_away_becomes_a_variant(heard, name):
    entity = grounded(pack(f"The {heard} is light.", name), product(name))[name]
    assert entity.variants == [heard]
    assert entity.confidence == "med"


def test_the_found_variant_gives_an_ambiguity():
    evidence = pack("The Myo Timer is light.")
    spec, _ = ground_spec(make_spec(**{**BARE, "entities": [product("Mylo Timer")]}), evidence)
    assert any("'Mylo Timer' and 'Myo Timer'" in text for text in spec.ambiguities)


@pytest.mark.parametrize(
    ("speech", "screen", "name"),
    [
        ("Two Mylo Timers are light.", "Mylo Timer", "Mylo Timer"),
        ("The Mylo Timer's light is on.", "Mylo Timer", "Mylo Timer"),
        ("Use Pelu 3 today.", "Pelu 4", "Pelu 4"),
        ("The motion is smooth.", "Notion", "Notion"),
        ("The Myla Timor is light.", "Mylo Timer", "Mylo Timer"),
        ("The Myo. Timer is light.", "Mylo Timer", "Mylo Timer"),
        ("The Myo Timer is light.", "Mylo Timer | Myo Timer", "Mylo Timer"),
    ],
    ids=["plural", "possessive", "digit", "one word", "two off", "two sentences", "on screen"],
)
def test_a_near_text_that_is_no_misspelling_gives_no_variant(speech, screen, name):
    assert grounded(pack(speech, screen), product(name))[name].variants == []


def test_a_concept_of_common_words_gets_no_speech_variant():
    entity = product("fast model", "concept")
    evidence = pack("The last model is light.", "fast model")
    assert grounded(evidence, entity)["fast model"].variants == []


def test_a_spelling_that_is_another_entity_gives_no_variant():
    other = ent(type="person", name="Anna Borg", source_tag="[ASR 00:00]", confidence="high")
    evidence = pack("Anna Borg is here.", "Anna Berg")
    found = grounded(evidence, product("Anna Berg", "person"), other)
    assert found["Anna Berg"].variants == []
    assert found["Anna Borg"].variants == []


@pytest.mark.parametrize(
    ("speech", "name"),
    [
        ("Bugün İstanbul Kart ile gez.", "İstanbul Kart"),
        ("Bugün İstanbl Kart ile gez.", "İstanbul Kart"),
        ("Yeni İzmi Timer burada.", "İzmir Timer"),
    ],
)
def test_a_turkish_capital_letter_does_not_stop_the_run(speech, name):
    assert name in grounded(pack(speech, name), product(name))


@pytest.mark.parametrize(
    ("speech", "name"),
    [
        ("What Google does is clear.", "Google Docs"),
        ("With Pelu then you wait.", "Pelu Thea"),
    ],
)
def test_a_common_word_after_a_name_gives_no_variant(speech, name):
    assert grounded(pack(speech, name), product(name))[name].variants == []
