
import pytest

from kernel.models import (
    CommentNote,
    DataItem,
    Example,
    Insight,
    Step,
)
from spec.extract import extract_spec
from spec.fakes import (
    BARE,
    EVIDENCE,
    FLOW_EVIDENCE,
    NGRAM,
    FakeProvider,
    action,
    clm,
    ent,
    make_spec,
    step,
    term,
)
from spec.ground import check_spec, ground_spec, source_use

pytestmark = pytest.mark.req("RS-10")


def test_a_tutorial_with_no_steps_becomes_an_explainer():
    grounded, notes = ground_spec(make_spec(content_type="tutorial", **BARE), NGRAM)
    assert grounded.content_type == "explainer"
    assert notes == ["Changed the type from tutorial to explainer: the source gives no steps"]


def test_a_tutorial_with_steps_stays_a_tutorial():
    stepped = make_spec(
        content_type="tutorial",
        steps=[Step(action="Run the model", source_tag="[ASR 00:01]")],
        **BARE,
    )
    grounded, notes = ground_spec(stepped, NGRAM)
    assert grounded.content_type == "tutorial"
    assert notes == []
    listed = make_spec(
        content_type="tutorial",
        insights=[
            Insight(kind="steps", point="Set up", details=["Run it"], source_tag="[ASR 00:01]")
        ],
        entities=[],
        claims=[],
    )
    assert ground_spec(listed, NGRAM)[0].content_type == "tutorial"


def test_next_actions_follow_the_order_of_the_work():
    spec = make_spec(
        next_actions=[
            action("research", "Read"),
            action("measure", "Time it"),
            action("build", "Make it"),
            action("research", "Read more"),
            action("feasibility_check", "Check it"),
            action("build", "none"),
        ],
        **BARE,
    )
    grounded, _ = ground_spec(spec, NGRAM)
    assert [a.action for a in grounded.next_actions] == [
        "Check it",
        "Make it",
        "Time it",
        "Read",
        "Read more",
    ]


def test_an_unproven_technique_gets_a_feasibility_check_first():
    spec = make_spec(
        content_type="explainer",
        proof="spoken_only",
        terms=[term("ngram table")],
        claims=[clm(claim="Speed stays", source_tag="[ASR 00:06]", how_to_verify="Time it")],
        next_actions=[action("measure", "Time it")],
        entities=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, NGRAM)
    first = grounded.next_actions[0]
    assert first.kind == "feasibility_check"
    assert "ngram table" in first.action
    assert first.pass_test
    assert [a.kind for a in grounded.next_actions] == ["feasibility_check", "measure"]


def test_no_feasibility_check_is_added_when_one_is_there_or_the_source_shows_numbers():
    claims = [clm(claim="Speed stays", source_tag="[ASR 00:06]", how_to_verify="Time it")]
    given = make_spec(
        content_type="explainer",
        proof="spoken_only",
        claims=claims,
        next_actions=[action("feasibility_check", "Find the tool")],
        entities=[],
        insights=[],
    )
    assert len(ground_spec(given, NGRAM)[0].next_actions) == 1
    proven = make_spec(
        content_type="explainer", proof="numbers", claims=claims, entities=[], insights=[]
    )
    assert ground_spec(proven, NGRAM)[0].next_actions == []
    news = make_spec(
        content_type="news", proof="spoken_only", claims=claims, entities=[], insights=[]
    )
    assert ground_spec(news, NGRAM)[0].next_actions == []


def test_a_flow_with_an_example_needs_a_build_step_with_a_pass_test():
    parts = dict(
        flow=[step("Policy Gate")],
        examples=[Example(input="a", decision="d", result="b", source_tag="[ASR 00:01]")],
    )
    finding = "No build step with a pass test: the source gives a flow and an example"
    research = make_spec(next_actions=[action("research", "Read"), action("build", "Make")])
    assert finding in check_spec(research.model_copy(update=parts), FLOW_EVIDENCE)
    built = make_spec(next_actions=[action("build", "Make a gate", "It blocks the delete")])
    assert finding not in check_spec(built.model_copy(update=parts), FLOW_EVIDENCE)
    assert finding not in check_spec(research, FLOW_EVIDENCE)


def test_a_comment_note_must_cite_a_comment():
    spec = make_spec(
        comment_notes=[
            CommentNote(kind="question", text="Which runner?", source_tag="comment 1"),
            CommentNote(kind="correction", text="It is wrong", source_tag="[ASR 00:01]"),
            CommentNote(kind="other", text="none", source_tag="[COMMENT 2]"),
        ],
        **BARE,
    )
    grounded, notes = ground_spec(spec, NGRAM)
    assert [(n.text, n.source_tag) for n in grounded.comment_notes] == [
        ("Which runner?", "[COMMENT 1]")
    ]
    assert notes == ["Dropped comment note 'It is wrong': it cites no comment"]


def test_unknown_tags_of_terms_steps_and_comment_notes_are_findings():
    spec = make_spec(
        terms=[term("ngram table", tag="[OCR f9]")],
        steps=[Step(action="Run it", source_tag="[OCR f8]")],
        comment_notes=[CommentNote(kind="link", text="A link", source_tag="[COMMENT 9]")],
    )
    findings = check_spec(spec, NGRAM)
    assert "Term 'ngram table' cites unknown tag [OCR f9]" in findings
    assert "Step 'Run it' cites unknown tag [OCR f8]" in findings
    assert "Comment note 'A link' cites unknown tag [COMMENT 9]" in findings


def test_source_use_counts_the_cited_frames_and_comments():
    spec = make_spec(
        entities=[
            ent(type="product", name="Qwen 4", confidence="high", source_tag="[OCR f2]"),
            ent(type="product", name="Qwen 4", confidence="high", source_tag="ocr f2"),
        ],
        comment_notes=[
            CommentNote(kind="question", text="Which runner?", source_tag="[COMMENT 1]")
        ],
    )
    assert source_use(spec, NGRAM) == {
        "ocr_frames": 1,
        "ocr_frames_cited": 1,
        "comments": 2,
        "comments_cited": 1,
    }
    assert source_use(make_spec(), EVIDENCE) == {
        "ocr_frames": 0,
        "ocr_frames_cited": 0,
        "comments": 0,
        "comments_cited": 0,
    }


def test_testable_now_is_no_when_the_source_gives_no_steps_and_no_flow():
    spec = make_spec(testable_now=True, blocker="", entities=[], insights=[])
    grounded, notes = ground_spec(spec, NGRAM)
    blocker = "the source gives no steps, and no flow with an example"
    assert (grounded.testable_now, grounded.blocker) == (False, blocker)
    assert notes == [f"Changed testable_now to no: {blocker}"]


def test_testable_now_is_no_when_the_source_gives_no_claim_and_no_example():
    spec = make_spec(
        testable_now=True, steps=[Step(action="Run it", source_tag="[ASR 00:01]")], **BARE
    )
    grounded, _ = ground_spec(spec, NGRAM)
    assert grounded.blocker == "the source gives no testable claim and no example"


def test_the_blocker_of_the_model_stays_and_an_empty_blocker_gets_the_reason_of_the_code():
    named = make_spec(blocker="The runner is unknown", entities=[], insights=[])
    assert ground_spec(named, NGRAM)[0].blocker == "The runner is unknown"
    silent = make_spec(blocker="", entities=[], insights=[])
    grounded, notes = ground_spec(silent, NGRAM)
    assert grounded.blocker == "the source gives no steps, and no flow with an example"
    assert notes == []


def test_testable_now_stays_yes_with_steps_and_a_claim_and_holds_no_blocker():
    spec = make_spec(
        testable_now=True,
        blocker="none",
        steps=[Step(action="Run it", source_tag="[ASR 00:01]")],
        entities=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, NGRAM)
    assert (grounded.testable_now, grounded.blocker) == (True, "")
    assert notes == []


def test_a_list_item_of_one_word_is_dropped():
    answer = make_spec(
        research_questions=["Is it fast?", "source_tag_placeholder", " "],
        ambiguities=["The runner is not named", "placeholder"],
    ).model_dump_json()
    spec = extract_spec(EVIDENCE, FakeProvider([answer]))
    assert spec.research_questions == ["Is it fast?"]
    assert spec.ambiguities == ["The runner is not named"]


def test_a_claim_with_two_metrics_is_a_finding():
    joined = clm(
        claim="Better and as fast",
        metric="KL divergence and speed",
        source_tag="[ASR 00:01]",
        how_to_verify="Test it",
    )
    single = clm(
        claim="As fast", metric="tokens per second", source_tag="[ASR 00:01]", how_to_verify="v"
    )
    findings = check_spec(make_spec(claims=[joined, single]), EVIDENCE)
    assert findings == ["Claim 'Better and as fast' names more than one metric: split the claim"]


def test_prompt_asks_for_one_metric_in_a_claim_and_no_chatter():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    for words in ("exactly one metric", "is chatter", "is a product", "speech-to-text"):
        assert words in prompt, words


def test_a_question_that_is_only_a_tag_is_dropped_and_a_data_item_shows_one_time():
    item = DataItem(what="Speed test", why="verify", where_to_get="maker site", priority="P1")
    answer = make_spec(
        research_questions=["Is it fast? [ASR 00:01]", "source_tag: [ASR 00:01]"],
        data_to_collect=[item, item.model_copy(update={"priority": "P3"})],
    ).model_dump_json()
    spec = extract_spec(EVIDENCE, FakeProvider([answer]))
    assert spec.research_questions == ["Is it fast?"]
    assert spec.data_to_collect == [item]


def test_a_pass_threshold_with_a_number_that_the_evidence_does_not_hold_is_removed():
    spec = make_spec(
        claims=[
            clm(
                claim="Size grows",
                metric="size",
                pass_threshold="10 gigs more",
                source_tag="[ASR 00:06]",
                how_to_verify="Look",
            ),
            clm(
                claim="Speed stays",
                metric="speed",
                pass_threshold="within 5 percent",
                source_tag="[ASR 00:06]",
                how_to_verify="Time it",
            ),
            clm(
                claim="It works",
                metric="result",
                pass_threshold="the run ends",
                source_tag="[ASR 00:06]",
                how_to_verify="Run it",
            ),
        ],
        entities=[],
        insights=[],
    )
    grounded, notes = ground_spec(spec, NGRAM)
    assert [c.pass_threshold for c in grounded.claims] == ["10 gigs more", "", "the run ends"]
    assert notes == [
        "Removed the pass threshold 'within 5 percent' of the claim 'Speed stays': "
        "the evidence does not hold the number"
    ]
