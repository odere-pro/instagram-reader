import pytest

from kernel.models import Evidence, Example, Insight, Step
from spec.fakes import clm, ent, fact, make_spec
from spec.ground import check_spec, ground_spec

pytestmark = pytest.mark.req("RS-10")


def pack(*lines, language="en"):
    rows = [f"[ASR 00:0{turn}] {line}" for turn, line in enumerate(lines)]
    text = "\n".join(["<evidence>", "[CAPTION] Orbix", f"[LANG] {language}", *rows, "</evidence>"])
    tags = ["[CAPTION]", "[LANG]", *(row.split("]")[0] + "]" for row in rows)]
    return Evidence(text=text, tags=tags)


def grounded(evidence, *facts):
    spec = make_spec(facts=list(facts), entities=[], claims=[], insights=[])
    done, notes = ground_spec(spec, evidence)
    return [f"{f.value} {f.unit}".strip() for f in done.facts], notes


def said(value, unit="", name="size"):
    return fact(value, "[ASR 00:00]", name=name, unit=unit)


def test_two_facts_with_another_decimal_mark_both_stay():
    evidence = pack("latency 15 s before and 1.5 s after")
    facts = [said("15", "s", "latency"), said("1.5", "s", "latency")]
    assert grounded(evidence, *facts) == (["15 s", "1.5 s"], [])


def test_two_facts_whose_names_differ_in_a_decimal_mark_both_stay():
    evidence = pack("Kavo 1.5 and Kavo 15 need 8 GB")
    facts = [said("8", "GB", "Kavo 1.5"), said("8", "GB", "Kavo 15")]
    assert grounded(evidence, *facts) == (["8 GB", "8 GB"], [])


def test_two_facts_with_another_unit_both_stay():
    evidence = pack("it takes 15 s, then 15 ms")
    assert grounded(evidence, said("15", "s"), said("15", "ms")) == (["15 s", "15 ms"], [])


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (said("8", "GB"), said("8", "gb")),
        (said("8", "GB"), said("8 GB")),
        (said("8", "GB"), said("8 GB", "GB")),
        (said("2,500"), said("2500")),
        (said("8", name="Memory Size"), said("8", name="memory size")),
        (said("8", name="memory-size"), said("8", name="memory size")),
    ],
)
def test_one_fact_in_two_forms_stays_one_time(first, second):
    values, notes = grounded(pack("8 GB of memory for 2,500 dollars"), first, second)
    assert (len(values), notes) == (1, [])


@pytest.mark.parametrize("name", ["OCR", "ASR", "CAPTION", "LANG", "UK", "Evidence"])
def test_a_name_that_only_the_marks_of_the_pack_hold_is_a_finding(name):
    invented = ent(type="product", name=name, source_tag="[CAPTION]", confidence="low")
    findings = check_spec(make_spec(entities=[invented]), pack("a lamp", language="uk"))
    assert f"Entity {name!r} is not in the evidence text" in findings


@pytest.mark.parametrize("given", [said("15", "GB"), said("15", "gigabytes"), said("15", "$")])
def test_a_fact_with_a_unit_that_the_evidence_does_not_give_the_number_is_dropped(given):
    values, notes = grounded(pack("it runs in 15 seconds with 8 GB"), given)
    assert values == []
    assert notes == [
        f"Dropped fact 'size' = '15' {given.unit!r}: the evidence gives the number another unit"
    ]


@pytest.mark.parametrize(
    ("line", "value", "unit"),
    [
        ("it runs in 15 seconds", "15", "s"),
        ("a 15-minute talk", "15", "min"),
        ("it costs $15", "15", "USD"),
        ("it costs 15 dollars", "$15", ""),
        ("it needs 10 gigs", "10", "GB"),
        ("it needs 10 gigs", "10 GB", ""),
        ("1-5 minutes", "1-5", "minutes"),
        ("it has 15 of them", "15", "GB"),
        ("it takes 15 zorks", "15", "GB"),
        ("15 s or 15 GB", "15", "GB"),
        ("it hits 90 percent", "90", "%"),
        ("a 5G phone", "5G", ""),
        ("it costs 12 000 kr", "12000", "SEK"),
    ],
)
def test_a_fact_with_the_unit_of_the_evidence_in_another_form_or_with_no_unit_stays(
    line, value, unit
):
    assert grounded(pack(line), said(value, unit)) == ([f"{value} {unit}".strip()], [])


SECONDS = pack("Orbix answers in 15 seconds. First open the box")


def numbers(**fields):
    findings = check_spec(make_spec(**fields), SECONDS)
    return [line for line in findings if "the evidence does not hold it" in line]


def test_a_number_of_a_comparison_that_the_evidence_does_not_hold_is_a_finding():
    rows = ["Orbix: 99 GB", "Orbix: 15 seconds"]
    insight = Insight(kind="comparison", point="Size", details=rows, source_tag="[ASR 00:00]")
    assert numbers(insights=[insight]) == [
        "Insight 'Size' gives 99 GB: the evidence does not hold it"
    ]


def test_a_number_with_another_unit_is_a_finding():
    claim = clm(claim="Orbix needs 15 GB", source_tag="[ASR 00:00]", how_to_verify="Test it")
    assert numbers(claims=[claim]) == [
        "Claim 'Orbix needs 15 GB' gives 15 GB: the evidence does not hold it"
    ]


def test_each_text_of_a_claim_a_step_and_an_example_is_read():
    claim = clm(
        claim="Orbix is fast", source_tag="[ASR 00:00]", how_to_verify="Run it 50 times"
    ).model_copy(update={"metric": "time over 7 runs", "baseline": "30 s"})
    example = Example(input="6 files", decision="", result="stops at 77%", source_tag="[CAPTION]")
    found = numbers(
        claims=[claim],
        steps=[Step(action="Wait 45 minutes", source_tag="[CAPTION]")],
        examples=[example],
    )
    assert sorted(found) == [
        "Claim 'Orbix is fast' gives 7, 30 s: the evidence does not hold it",
        "Example '6 files' gives 6, 77%: the evidence does not hold it",
        "Step 'Wait 45 minutes' gives 45 minutes: the evidence does not hold it",
    ]


def test_the_number_of_a_list_item_is_no_number_of_the_content():
    rows = ["1. Open the box", "2) Wait 15 s", "Step 3: Close it"]
    insight = Insight(kind="steps", point="Set up", details=rows, source_tag="[ASR 00:00]")
    step = Step(action="4. Open the box", source_tag="[ASR 00:00]")
    assert numbers(insights=[insight], steps=[step]) == []


def test_a_pass_threshold_with_another_unit_becomes_empty_with_a_finding():
    claim = clm(claim="It is fast", source_tag="[ASR 00:00]", how_to_verify="Test it")
    claims = [claim.model_copy(update={"pass_threshold": text}) for text in ("15 GB", "15 s")]
    done, notes = ground_spec(make_spec(claims=claims, entities=[], insights=[]), SECONDS)
    assert [c.pass_threshold for c in done.claims] == ["", "15 s"]
    assert notes == [
        "Removed the pass threshold '15 GB' of the claim 'It is fast': "
        "the evidence does not hold the number"
    ]
