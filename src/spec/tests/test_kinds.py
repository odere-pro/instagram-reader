import pytest

from kernel.models import Evidence
from spec.fakes import BARE, clm, ent, fact, make_spec
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")

BENCH = Evidence(
    text=(
        "<evidence>\n[CAPTION] Orbix Kettle speed test.\n"
        "[ASR 00:00] Here are the test numbers.\n"
        "[OCR f2] Before | 45 seconds\n[OCR f3] After | 15 seconds\n"
        "[OCR f4] Tank | 2 litres\n</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:00]", "[OCR f2]", "[OCR f3]", "[OCR f4]"],
)
CLAIM = [clm(claim="It boils faster", source_tag="[OCR f3]", how_to_verify="Time it")]
BEFORE = fact("45", "[OCR f2]", name="Before time", unit="seconds")
AFTER = fact("15", "[OCR f3]", name="After time", unit="seconds")
PROOF_REMARK = "Changed the proof from spoken_only to numbers"


def bench_spec(**over):
    fields = dict(
        content_type="explainer",
        proof="spoken_only",
        entities=[],
        insights=[],
        claims=CLAIM,
        facts=[BEFORE, AFTER],
    )
    return make_spec(**{**fields, **over})


def test_two_values_of_one_unit_with_a_claim_make_the_proof_numbers():
    spec, remarks = ground_spec(bench_spec(), BENCH)
    assert spec.proof == "numbers"
    assert [r for r in remarks if r.startswith(PROOF_REMARK)] == [
        f"{PROOF_REMARK}: the source shows 2 values in seconds"
    ]


def test_a_unit_inside_the_value_counts_too():
    facts = [
        fact("45 seconds", "[OCR f2]", name="Before time"),
        fact("15 Seconds", "[OCR f3]", name="After time"),
    ]
    spec, _ = ground_spec(bench_spec(facts=facts), BENCH)
    assert spec.proof == "numbers"


def test_the_proof_none_with_a_claim_becomes_numbers_too():
    spec, _ = ground_spec(bench_spec(proof="none"), BENCH)
    assert spec.proof == "numbers"


def test_the_new_proof_stops_the_feasibility_check():
    spec, _ = ground_spec(bench_spec(), BENCH)
    assert [a for a in spec.next_actions if a.kind == "feasibility_check"] == []


@pytest.mark.parametrize(
    "over",
    [
        dict(facts=[BEFORE]),
        dict(facts=[BEFORE, fact("2", "[OCR f4]", name="Tank size", unit="litres")]),
        dict(facts=[BEFORE, fact("45", "[OCR f2]", name="First time", unit="seconds")]),
        dict(facts=[fact("45", "[OCR f2]", name="a"), fact("15", "[OCR f3]", name="b")]),
        dict(facts=[BEFORE, fact("Orbix Kettle speed test", name="Title", unit="seconds")]),
        dict(claims=[]),
    ],
    ids=["one value", "two units", "one value twice", "no unit", "no number", "no claim"],
)
def test_the_proof_stays_without_two_values_of_one_unit_and_a_claim(over):
    spec, remarks = ground_spec(bench_spec(**over), BENCH)
    assert spec.proof == "spoken_only"
    assert not [r for r in remarks if r.startswith(PROOF_REMARK)]


def test_a_before_and_after_table_makes_a_screen_recording_numbers():
    spec, remarks = ground_spec(bench_spec(proof="screen_recording"), BENCH)
    assert spec.proof == "numbers"
    assert (
        "Changed the proof from screen_recording to numbers: the source shows 2 values in seconds"
        in remarks
    )


def test_a_screen_recording_with_two_settings_stays_a_screen_recording():
    evidence = Evidence(
        text=(
            "<evidence>\n[ASR 00:00] It runs well.\n"
            "[OCR f2] Minimum | 8 GB\n[OCR f3] Best | 16 GB\n</evidence>"
        ),
        tags=["[ASR 00:00]", "[OCR f2]", "[OCR f3]"],
    )
    facts = [
        fact("8", "[OCR f2]", name="Minimum", unit="GB"),
        fact("16", "[OCR f3]", name="Best", unit="GB"),
    ]
    spec, _ = ground_spec(bench_spec(proof="screen_recording", facts=facts), evidence)
    assert spec.proof == "screen_recording"


def test_a_proof_of_the_model_other_than_no_proof_stays():
    spec, _ = ground_spec(bench_spec(proof="demo"), BENCH)
    assert spec.proof == "demo"


def launch(caption, extra=""):
    return Evidence(
        text=f"<evidence>\n[CAPTION] {caption}\n[ASR 00:00] Music plays.\n{extra}</evidence>",
        tags=["[CAPTION]", "[ASR 00:00]", "[COMMENT 1]"],
    )


TYPE_REMARK = "Changed the type from other to product_promo: the caption announces a product"


@pytest.mark.parametrize(
    "caption",
    ["New drop, link soon", "Our latest collection is here", "Shop now", "Launching tomorrow"],
)
def test_the_type_other_with_a_launch_caption_becomes_product_promo(caption):
    spec, remarks = ground_spec(make_spec(content_type="other", **BARE), launch(caption))
    assert spec.content_type == "product_promo"
    assert TYPE_REMARK in remarks


def test_the_type_other_stays_without_a_launch_caption():
    spec, remarks = ground_spec(make_spec(content_type="other", **BARE), launch("Trip day"))
    assert spec.content_type == "other"
    assert TYPE_REMARK not in remarks


def test_a_launch_word_in_a_comment_does_not_change_the_type():
    evidence = launch("Trip day", "[COMMENT 1] New drop when?\n")
    spec, _ = ground_spec(make_spec(content_type="other", **BARE), evidence)
    assert spec.content_type == "other"


def test_a_type_of_the_model_other_than_other_stays():
    spec, _ = ground_spec(make_spec(content_type="news", **BARE), launch("New drop, link soon"))
    assert spec.content_type == "news"


TRIP_REMARK = "Changed the type from other to travel: the Reel names places and tells of a trip"


def trip(caption, speech="Music plays.", extra=""):
    lines = f"[CAPTION] {caption}\n[ASR 00:00] {speech}\n[OCR f1] Valdoria Zento Lamp\n{extra}"
    return Evidence(
        text=f"<evidence>\n{lines}</evidence>",
        tags=["[CAPTION]", "[ASR 00:00]", "[OCR f1]", "[COMMENT 1]"],
    )


def named(*types):
    names = ("Valdoria", "Zento Lamp")
    entities = [
        ent(type=kind, name=name, confidence="high", source_tag="[OCR f1]")
        for kind, name in zip(types, names, strict=False)
    ]
    return make_spec(content_type="other", entities=entities, claims=[], insights=[])


@pytest.mark.req("RS-39")
@pytest.mark.parametrize(
    ("caption", "speech"),
    [
        ("Valdoria at sunrise", "We drove through the night to get here."),
        ("Three things to know before Valdoria", "The hostel is cheap."),
        ("Valdoria was not on our list", "Our flight was late, so we stayed one night."),
        ("A weekend in Valdoria", "Music plays."),
        ("Valdoria", "We took the ferry and then we hiked to the top."),
    ],
)
def test_the_type_other_with_places_only_and_a_trip_word_becomes_travel(caption, speech):
    spec, remarks = ground_spec(named("place"), trip(caption, speech))
    assert spec.content_type == "travel"
    assert TRIP_REMARK in remarks


@pytest.mark.req("RS-39")
def test_places_with_no_trip_word_keep_the_type_other():
    spec, remarks = ground_spec(named("place"), trip("Quick look", "Here it is again."))
    assert spec.content_type == "other"
    assert TRIP_REMARK not in remarks


@pytest.mark.req("RS-39")
@pytest.mark.parametrize("kinds", [("place", "product"), ("place", "organization"), ()])
def test_a_trip_word_with_another_kind_of_entity_or_none_keeps_the_type_other(kinds):
    spec, _ = ground_spec(named(*kinds), trip("Valdoria", "We stayed one night."))
    assert spec.content_type == "other"


@pytest.mark.req("RS-39")
def test_a_trip_word_in_a_comment_or_inside_a_word_does_not_change_the_type():
    evidence = trip("Quick look", "The strain is new.", "[COMMENT 1] Nice trip, which hotel?\n")
    spec, _ = ground_spec(named("place"), evidence)
    assert spec.content_type == "other"


@pytest.mark.req("RS-39")
def test_a_type_other_than_other_stays_with_a_trip_word():
    spec = named("place").model_copy(update={"content_type": "news"})
    grounded, _ = ground_spec(spec, trip("Valdoria", "The ferry stops in October."))
    assert grounded.content_type == "news"


@pytest.mark.parametrize(
    "caption",
    ["How to order now in a restaurant", "The new product manager role", "A new product team"],
)
def test_a_how_to_and_a_job_do_not_announce_a_product(caption):
    spec, _ = ground_spec(make_spec(content_type="other", **BARE), launch(caption))
    assert spec.content_type == "other"


@pytest.mark.parametrize(
    "caption",
    ["Our new product is here", "How to order: shop now", "New product, managers love it"],
)
def test_a_product_caption_near_such_words_still_becomes_product_promo(caption):
    spec, _ = ground_spec(make_spec(content_type="other", **BARE), launch(caption))
    assert spec.content_type == "product_promo"


SIZES = Evidence(
    text=(
        "<evidence>\n[CAPTION] A desk 120 cm wide, 60 cm deep. Then 130 cm.\n"
        "[OCR f1] 72% then 85 percent\n</evidence>"
    ),
    tags=["[CAPTION]", "[OCR f1]"],
)


def size(value, name):
    return fact(value, name=name, unit="cm")


def proof_of(*facts):
    claims = [clm(claim="It fits", source_tag="[CAPTION]", how_to_verify="Measure it")]
    return ground_spec(bench_spec(claims=claims, facts=list(facts)), SIZES)[0].proof


def test_two_dimensions_of_one_item_are_no_comparison():
    assert proof_of(size("120", "Desk width"), size("60", "Desk depth")) == "spoken_only"
    assert proof_of(size("120 cm wide", "Desk"), size("60 cm deep", "Desk")) == "spoken_only"


def test_two_values_of_one_dimension_are_a_comparison():
    assert proof_of(size("120", "Old width"), size("130", "New width")) == "numbers"
    assert proof_of(size("120", "Width before"), size("130", "After")) == "numbers"


def test_a_dimension_word_beside_another_unit_does_not_stop_the_proof():
    facts = [
        fact("45", "[OCR f2]", name="Deep scan", unit="seconds"),
        fact("15", "[OCR f3]", name="Long scan", unit="seconds"),
    ]
    assert ground_spec(bench_spec(facts=facts), BENCH)[0].proof == "numbers"


@pytest.mark.parametrize(
    "facts",
    [
        [fact("72%", "[OCR f1]", name="Old"), fact("85%", "[OCR f1]", name="New")],
        [fact("72", "[OCR f1]", name="Old", unit="%"), fact("85 percent", "[OCR f1]", name="New")],
    ],
)
def test_two_values_with_a_percent_sign_make_the_proof_numbers(facts):
    assert proof_of(*facts) == "numbers"
