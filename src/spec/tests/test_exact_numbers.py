import pytest

from kernel.models import Evidence
from spec.amounts import missing_amounts
from spec.fakes import BARE, clm, ent, fact, make_spec, term
from spec.ground import ground_spec
from spec.match import holds

pytestmark = pytest.mark.req("RS-10")


def pack(*lines: str) -> Evidence:
    tags = [line.split("] ")[0] + "]" for line in lines]
    return Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)


def grounded(caption: str, **fields):
    return ground_spec(make_spec(**{**BARE, **fields}), pack(f"[CAPTION] {caption}"))[0]


@pytest.mark.parametrize(
    ("caption", "value", "unit", "stays"),
    [
        ("It has 10k users", "10", "users", False),
        ("It has 10K users", "10k", "users", True),
        ("It has 10k users", "10", "k", True),
        ("It has 10 users", "10", "users", True),
        ("Keep it at 18 degrees", "-18", "degrees", False),
        ("Keep it at -18 degrees", "-18", "degrees", True),
        ("Keep it at \u221218 degrees", "-18", "degrees", True),
        ("Keep it at minus 18 degrees", "-18", "degrees", True),
        ("Keep it at 10-18 degrees", "-18", "degrees", False),
        ("A lamp of 10,20,30 cm", "10", "cm", True),
        ("A lamp of 10,20,30 cm", "20", "cm", True),
        ("A lamp of 10,20,30 cm", "30", "cm", True),
        ("It has 1,000,000 users", "1", "users", False),
        ("It costs Rs.500", "500", "", True),
        ("The rate is .500", "500", "", False),
        ("The price is ₹1,00,000 only", "1,00,000", "", True),
        ("The sizes are 10,20,30 cm", "10,20,30", "cm", True),
        ("It has 10k users", "10", "thousand users", True),
        ("It has 10k users", "10 thousand", "users", True),
        ("It has 10 thousand users", "10k", "users", True),
        ("It has 10 thousand users", "20k", "users", False),
        ("The light is 3000K", "3000 K", "", True),
    ],
)
def test_a_fact_stays_only_with_the_number_of_the_source(caption, value, unit, stays) -> None:
    facts = grounded(caption, facts=[fact(value, unit=unit)]).facts
    assert [f.value for f in facts] == ([value] if stays else [])


@pytest.mark.parametrize(
    ("text", "missing"), [("10k users", []), ("10,000 users", []), ("20k users", ["20k"])]
)
def test_a_number_in_thousands_is_one_number_in_two_forms(text, missing) -> None:
    assert missing_amounts("it has 10k users", text) == missing


def test_a_term_with_an_empty_definition_gives_an_open_question() -> None:
    spec = grounded(
        "It uses an ngram table",
        terms=[term("ngram table", "defined", "not stated in source", "[CAPTION]")],
    )
    assert any("ngram table" in point for point in spec.ambiguities)


def test_two_names_that_differ_in_a_vowel_sign_stay_two() -> None:
    names = ["\u0926\u093e\u0932", "\u0926\u093f\u0932"]
    made = [
        ent(type="product", name=name, source_tag="[CAPTION]", confidence="high") for name in names
    ]
    assert [e.name for e in grounded(" ".join(names), entities=made).entities] == names


def test_one_number_in_two_forms_is_no_comparison() -> None:
    evidence = pack("[CAPTION] It loads in 1,000 ms", "[OCR f1] 1000 ms")
    claim = clm(claim="It is fast", source_tag="[CAPTION]", how_to_verify="x")
    facts = [
        fact("1,000", name="load", unit="ms"),
        fact("1000", "[OCR f1]", name="latency", unit="ms"),
    ]
    spec = make_spec(**{**BARE, "proof": "spoken_only", "claims": [claim], "facts": facts})
    assert ground_spec(spec, evidence)[0].proof == "spoken_only"


def test_a_word_with_a_dot_before_a_number_holds_the_number() -> None:
    assert holds("pay rs.500 now", "500")
    assert not holds("version 3.12.500", "500")


def test_a_group_of_an_indian_price_is_no_number_of_its_own() -> None:
    assert not holds("The price is \u20b91,00,000", "100")
    assert missing_amounts("Pune: \u20b91,00,000", "Pune: \u20b91,00,000") == []


def test_one_threshold_in_two_forms_has_support() -> None:
    assert missing_amounts("It has 10k users", "more than 10 thousand users") == []
    assert missing_amounts("It has 10k users", "10 k users") == []
    assert missing_amounts("It has 10k users", "11 thousand users") == ["11 thousand"]
