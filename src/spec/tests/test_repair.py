import pytest

from kernel.models import Evidence, Example
from spec.fakes import BARE, FLOW_EVIDENCE, action, clm, ent, make_spec, step
from spec.ground import check_spec, ground_spec

pytestmark = pytest.mark.req("RS-10")

REMARK = "Changed the source tag of 1 item(s): the evidence does not hold the cited tag"

LAMP = Evidence(
    text=(
        "<evidence>\n[CAPTION] Zento Lamp cuts the setup time.\n"
        "[ASR 00:00] Zento Lamp cuts the setup time in half.\n"
        "[ASR 00:05] One limit: it works only for projects with one user.\n"
        "[OCR f1] Zento Lamp\n</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:00]", "[ASR 00:05]", "[OCR f1]"],
)


def lamp(source_tag):
    return ent(type="product", name="Zento Lamp", source_tag=source_tag, confidence="high")


def claim(text, source_tag):
    return clm(claim=text, source_tag=source_tag, how_to_verify="Time it")


@pytest.mark.parametrize("bad", ["", "[OCR f9]", "[PROOF]"], ids=["empty", "no frame", "no kind"])
def test_an_unknown_tag_becomes_the_tag_of_the_line_that_holds_the_name(bad):
    spec, remarks = ground_spec(make_spec(**{**BARE, "entities": [lamp(bad)]}), LAMP)
    assert spec.entities[0].source_tag == "[OCR f1]"
    assert REMARK in remarks
    assert not [f for f in check_spec(spec, LAMP) if "unknown tag" in f]


def test_an_unknown_tag_beside_a_known_tag_is_dropped():
    spec, _ = ground_spec(make_spec(**{**BARE, "entities": [lamp("[CAPTION, OCR f9]")]}), LAMP)
    assert spec.entities[0].source_tag == "[CAPTION]"


@pytest.mark.parametrize(
    ("moment", "start"),
    [("00:03", "[ASR 00:00]"), ("00:07", "[ASR 00:05]")],
    ids=["inside the first line", "inside the last line"],
)
def test_a_moment_inside_a_speech_line_becomes_the_tag_of_that_line(moment, start):
    claims = [claim("It is quicker", f"[ASR {moment}]")]
    spec, remarks = ground_spec(make_spec(**{**BARE, "claims": claims}), LAMP)
    assert spec.claims[0].source_tag == start
    assert REMARK in remarks


def test_a_moment_long_after_the_last_speech_line_stays_unknown():
    claims = [claim("It is quicker", "[ASR 02:00]")]
    spec, _ = ground_spec(make_spec(**{**BARE, "claims": claims}), LAMP)
    assert spec.claims[0].source_tag == "[ASR 02:00]"


def test_a_moment_before_the_first_speech_line_stays_unknown():
    text = "<evidence>\n[ASR 00:09] It is fast\n</evidence>"
    late = Evidence(text=text, tags=["[ASR 00:09]"])
    claims = [claim("Battery lasts", "[ASR 00:02]")]
    spec, _ = ground_spec(make_spec(**{**BARE, "claims": claims}), late)
    assert spec.claims[0].source_tag == "[ASR 00:02]"


def test_a_claim_in_other_words_gets_the_line_with_most_of_its_words():
    claims = [claim("Zento Lamp works for projects with one user", "[ASR 09:99]")]
    spec, _ = ground_spec(make_spec(**{**BARE, "claims": claims}), LAMP)
    assert spec.claims[0].source_tag == "[ASR 00:05]"


def test_an_item_that_no_line_supports_keeps_its_unknown_tag_and_the_finding():
    claims = [claim("Battery lasts eleven days", "[ASR 09:99]")]
    spec, remarks = ground_spec(make_spec(**{**BARE, "claims": claims}), LAMP)
    assert spec.claims[0].source_tag == "[ASR 09:99]"
    assert not [r for r in remarks if r.startswith("Changed the source tag")]
    assert [f for f in check_spec(spec, LAMP) if "unknown tag [ASR 09:99]" in f]


def test_known_tags_give_no_remark():
    _, remarks = ground_spec(make_spec(**{**BARE, "entities": [lamp("[CAPTION]")]}), LAMP)
    assert not [r for r in remarks if r.startswith("Changed the source tag")]


def case(text, result):
    return Example(input=text, decision="Policy Gate", result=result, source_tag="[ASR 00:01]")


SHOWN = [case("a job for 250 files", "blocked"), case("a job for 2 files", "runs")]
PASS_TEST = "The prototype gives each result of the source: 'a job for 250 files' gives 'blocked'; "


def flow_actions(**over):
    fields = {**BARE, "flow": [step("Policy Gate")], "examples": SHOWN, **over}
    spec, _ = ground_spec(make_spec(**fields), FLOW_EVIDENCE)
    return spec, [a for a in spec.next_actions if a.kind == "build"]


def test_a_flow_with_examples_gets_a_build_action_with_the_examples_as_its_test():
    spec, builds = flow_actions(next_actions=[action("research", "Read")])
    assert [a.pass_test for a in builds] == [PASS_TEST + "'a job for 2 files' gives 'runs'"]
    assert [a.kind for a in spec.next_actions] == ["build", "research"]
    assert not [f for f in check_spec(spec, FLOW_EVIDENCE) if f.startswith("No build step")]


def test_a_build_action_with_no_pass_test_gets_the_examples_as_its_test():
    _, builds = flow_actions(next_actions=[action("build", "Make a gate")])
    assert [a.action for a in builds] == ["Make a gate"]
    assert builds[0].pass_test.startswith(PASS_TEST)


def test_a_build_action_of_the_model_with_a_pass_test_stays():
    own = action("build", "Make a gate", "It blocks 250 files")
    assert flow_actions(next_actions=[own])[1] == [own]


@pytest.mark.parametrize(
    "over",
    [dict(flow=[]), dict(examples=[]), dict(examples=[case("a job for 250 files", "")])],
    ids=["no flow", "no example", "no result"],
)
def test_no_build_action_without_a_flow_and_an_example_with_a_result(over):
    assert flow_actions(next_actions=[], **over)[1] == []
