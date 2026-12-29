import pytest

from kernel.models import DataItem, Evidence, Insight
from spec.clean import drop_placeholders
from spec.fakes import BARE, clm, ent, fact, make_spec
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def grounded(caption, **fields):
    text = f"<evidence>\n[CAPTION] {caption}\n</evidence>"
    evidence = Evidence(text=text, tags=["[CAPTION]"])
    return ground_spec(make_spec(**{**BARE, **fields}), evidence)


@pytest.mark.parametrize(
    ("caption", "item"),
    [
        ("The Basic plan comes with 1,000 credits", "Basic: 1,000 credits"),
        ("The Pro plan comes with 2,500,000 credits", "Pro: 2,500,000 credits"),
        ("The Kavo tent weighs 1,5 kg", "Kavo: 1,5 kg"),
    ],
)
def test_a_mapping_item_keeps_a_number_with_a_comma(caption, item):
    insight = Insight(kind="mapping", point="Plans", details=[item], source_tag="[CAPTION]")
    spec, remarks = grounded(caption, insights=[insight])
    assert spec.insights[0].details == [item]
    assert not [remark for remark in remarks if "Dropped" in remark]


def test_a_mapping_item_with_another_number_with_a_comma_is_dropped():
    insight = Insight(
        kind="mapping", point="Plans", details=["Basic: 1,000 credits"], source_tag="[CAPTION]"
    )
    spec, _ = grounded("The Basic plan has 1 user and 000 credits", insights=[insight])
    assert spec.insights[0].details == []


@pytest.mark.parametrize(
    "text", ["12.05.25", "01.12.25", "3.09.25", "10.30 pm", "9.15am", "10.30 a.m."]
)
def test_a_short_date_or_a_time_after_a_name_is_no_version(text):
    lamp = ent(type="product", name="Zento Lamp", source_tag="[CAPTION]", confidence="high")
    spec, _ = grounded(f"Zento Lamp {text}", entities=[lamp], one_line_summary="A Zento Lamp")
    assert spec.facts == []


@pytest.mark.parametrize("version", ["3.12.10", "2.4", "24.04.1", "1.22.3"])
def test_a_version_that_looks_like_a_date_still_gives_the_fact(version):
    lamp = ent(type="product", name="Zento Lamp", source_tag="[CAPTION]", confidence="high")
    summary = "A Zento Lamp"
    spec, _ = grounded(f"Zento Lamp {version} is out", entities=[lamp], one_line_summary=summary)
    assert [f.value for f in spec.facts] == [version]


@pytest.mark.parametrize("value", ["50%", "$20", "20 €"])
def test_a_unit_inside_the_value_must_be_the_unit_of_the_evidence(value):
    spec, remarks = grounded("50 GB in 20 minutes", facts=[fact(value)])
    assert spec.facts == []
    assert any("another unit" in remark for remark in remarks)


@pytest.mark.parametrize(
    ("caption", "value"), [("It grew 50%", "50%"), ("It costs $20", "$20"), ("8 GB", "8 GB")]
)
def test_a_value_with_the_unit_of_the_evidence_stays(caption, value):
    assert [f.value for f in grounded(caption, facts=[fact(value)])[0].facts] == [value]


@pytest.mark.parametrize("text", ["none", "N/A", "not stated in source"])
def test_a_placeholder_in_a_unit_a_check_or_a_data_item_becomes_empty(text):
    data = DataItem(what="Speed test", why=text, where_to_get=text, priority="P1")
    claim = clm(claim="It is fast", source_tag="[CAPTION]", how_to_verify=text)
    spec = drop_placeholders(
        make_spec(facts=[fact("8", unit=text)], claims=[claim], data_to_collect=[data])
    )
    assert spec.facts[0].unit == ""
    assert spec.claims[0].how_to_verify == ""
    assert (spec.data_to_collect[0].why, spec.data_to_collect[0].where_to_get) == ("", "")


def test_a_data_item_with_a_placeholder_as_its_text_is_dropped():
    data = DataItem(what="none", why="verify", where_to_get="maker site", priority="P1")
    assert drop_placeholders(make_spec(data_to_collect=[data])).data_to_collect == []
