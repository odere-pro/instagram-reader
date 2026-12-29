import pytest

from kernel.models import Evidence
from spec.fakes import GROUNDS, ent, fact, make_spec
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def product(name, tag="[CAPTION]", kind="product"):
    return ent(type=kind, name=name, source_tag=tag, confidence="high")


def versions(spec, evidence):
    grounded, _ = ground_spec(spec, evidence)
    return [(f.name, f.value, f.source_tag) for f in grounded.facts if f.kind == "version"]


def editor_spec():
    return make_spec(
        entities=[product("Pelu Editor", "[OCR f1]")], claims=[], insights=[], facts=[]
    )


def pack(*lines):
    tags = [line.split("] ")[0] + "]" for line in lines]
    return Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)


def test_a_version_after_a_product_name_becomes_a_fact():
    spec = make_spec(entities=[product("Pelu Editor")], claims=[], insights=[], facts=[])
    assert versions(spec, GROUNDS) == [("Pelu Editor version", "2.4", "[CAPTION]")]


def test_a_product_name_that_holds_the_version_gives_one_fact():
    spec = make_spec(
        entities=[product("Pelu Editor 2.4"), product("Pelu Editor", kind="concept")],
        claims=[],
        insights=[],
        facts=[],
    )
    assert versions(spec, GROUNDS) == [("Pelu Editor version", "2.4", "[CAPTION]")]


def test_a_version_that_a_fact_holds_is_not_added_again():
    given = fact("2.4", kind="version", name="Pelu Editor version")
    spec = make_spec(entities=[product("Pelu Editor")], claims=[], insights=[], facts=[given])
    assert versions(spec, GROUNDS) == [("Pelu Editor version", "2.4", "[CAPTION]")]


@pytest.mark.parametrize(
    "line",
    [
        "[OCR f1] Pelu Editor 2.5 GB of memory",
        "[OCR f1] Pelu Editor 4.99 USD",
        "[OCR f1] Pelu Editor 99.5% uptime",
        "[OCR f1] Pelu Editor 3 steps",
        "[OCR f1] Pelu Editor is fast. 2.4 times",
    ],
)
def test_a_number_that_is_no_version_gives_no_fact(line):
    assert versions(editor_spec(), pack(line)) == []


def test_a_person_gets_no_version():
    spec = make_spec(
        entities=[product("Lena Ashby", "[OCR f1]", kind="person")],
        claims=[],
        insights=[],
        facts=[],
    )
    assert versions(spec, pack("[OCR f1] Lena Ashby 2.4")) == []


def test_a_version_with_a_v_and_three_parts_is_read():
    assert versions(editor_spec(), pack("[OCR f1] Pelu Editor v3.12.1 is out")) == [
        ("Pelu Editor version", "3.12.1", "[OCR f1]")
    ]


@pytest.mark.parametrize(
    "line",
    [
        "[OCR f1] Go fast with Django 4.2",
        "[OCR f1] Go tools: Pelu-Go 4.2",
        "[OCR f1] Go tools: pelu.go 4.2",
        "[OCR f1] Go 4.5 stars",
        "[OCR f1] Go 4.5★",
        "[OCR f1] Go 4.5/5",
        "[OCR f1] Go 4.5 out of 5",
        "[OCR f1] Go 6.7 inch",
        "[OCR f1] Go 6.7-inch screen",
        "[OCR f1] Go 1.8 kg",
        "[OCR f1] Go 3.2 GHz",
        "[OCR f1] Go 2.5 years",
        "[OCR f1] Go 1.5 million users",
        "[OCR f1] Go 12.05.2025",
        "[OCR f1] Go 1.5.2025",
    ],
)
def test_a_part_of_a_word_a_measure_and_a_date_give_no_version(line):
    spec = make_spec(entities=[product("Go", "[OCR f1]")], claims=[], insights=[], facts=[])
    assert versions(spec, pack(line)) == []


@pytest.mark.parametrize(
    ("line", "version"),
    [
        ("[OCR f1] Django 4.2 | Go 1.22.3", "1.22.3"),
        ("[OCR f1] -Go 1.22 in production", "1.22"),
        ("[OCR f1] Go 2024.1.3 w/ plugins", "2024.1.3"),
    ],
)
def test_a_whole_name_before_a_version_still_gives_the_fact(line, version):
    spec = make_spec(entities=[product("Go", "[OCR f1]")], claims=[], insights=[], facts=[])
    assert versions(spec, pack(line)) == [("Go version", version, "[OCR f1]")]
