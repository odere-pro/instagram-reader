
import pytest

from kernel.models import (
    FlowStep,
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
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")


def test_prompt_asks_for_each_new_part():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    for words in (
        "proof",
        "not_defined",
        "prerequisites",
        "expected_result",
        "a test can prove false",
        "analogy",
        "pass_threshold",
        "comment_notes",
        "feasibility_check",
        "pass_test",
        "variants",
        "concept",
        "protocol",
        "category",
        "explainer",
        "testable_now",
        "blocker",
        "the main point of the Reel",
        "An ambiguity is",
    ):
        assert words in prompt, words
    after = prompt.split("</evidence>")[-1]
    for words in ("ambiguities", "next_actions", "comment", "on-screen text"):
        assert words in after, words


def test_not_stated_text_becomes_empty():
    answer = make_spec(
        caveat="Not stated in source.",
        expected_result="not stated",
        flow=[FlowStep(name="LLM", role="Not stated in the source", source_tag="[OCR f3]")],
        claims=[
            clm(
                claim="It is fast",
                metric="speed",
                baseline="not stated in source",
                pass_threshold="N/A",
                source_tag="[ASR 00:01]",
                how_to_verify="Test it",
            )
        ],
        next_actions=[action("research", "Read more", "not stated in source")],
        prerequisites=["not stated in source", "A laptop"],
    ).model_dump_json()
    spec = extract_spec(FLOW_EVIDENCE, FakeProvider([answer]))
    assert spec.caveat == ""
    assert spec.expected_result == ""
    assert spec.flow[0].role == ""
    assert (spec.claims[0].baseline, spec.claims[0].pass_threshold) == ("", "")
    assert spec.next_actions[0].pass_test == ""
    assert spec.prerequisites == ["A laptop"]


def test_a_term_that_the_source_does_not_define_is_an_ambiguity_and_a_concept():
    spec = make_spec(terms=[term("ngram table"), term("KL divergence", "defined", "A score")])
    spec = spec.model_copy(update=BARE)
    grounded, notes = ground_spec(spec, NGRAM)
    assert grounded.ambiguities == ["The source does not define the term 'ngram table'"]
    assert [(e.type, e.name) for e in grounded.entities] == [
        ("concept", "ngram table"),
        ("concept", "KL divergence"),
    ]
    assert notes == []


def test_a_term_that_is_an_entity_is_not_added_again():
    spec = make_spec(
        terms=[term("ngram table")],
        entities=[
            ent(type="concept", name="Ngram Table", confidence="high", source_tag="[ASR 00:01]")
        ],
        claims=[],
        insights=[],
    )
    assert len(ground_spec(spec, NGRAM)[0].entities) == 1


def test_a_term_that_the_evidence_does_not_hold_is_dropped():
    spec = make_spec(terms=[term("flux capacitor")], **BARE)
    grounded, notes = ground_spec(spec, NGRAM)
    assert grounded.terms == []
    assert grounded.entities == []
    assert notes == ["Dropped term 'flux capacitor': the evidence does not hold it"]


def test_a_stage_with_no_description_is_an_ambiguity():
    spec = make_spec(
        flow=[FlowStep(name="LLM", role="", source_tag="[OCR f3]"), step("Policy Gate")], **BARE
    )
    grounded, _ = ground_spec(spec, FLOW_EVIDENCE)
    assert grounded.ambiguities == ["The source does not describe the stage 'LLM'"]


def test_missing_steps_are_an_ambiguity_for_an_explainer_only():
    explainer = make_spec(content_type="explainer", **BARE)
    assert ground_spec(explainer, NGRAM)[0].ambiguities == ["The source gives no steps"]
    promo = make_spec(content_type="product_promo", **BARE)
    assert ground_spec(promo, NGRAM)[0].ambiguities == []
    stepped = make_spec(
        content_type="explainer",
        steps=[Step(action="Run the model", source_tag="[ASR 00:01]")],
        **BARE,
    )
    assert ground_spec(stepped, NGRAM)[0].ambiguities == []


def test_a_measured_claim_with_no_baseline_and_no_threshold_is_an_ambiguity():
    spec = make_spec(
        claims=[
            clm(
                claim="Speed stays",
                metric="tokens per second",
                source_tag="[ASR 00:06]",
                how_to_verify="Time it",
            ),
            clm(
                claim="Size grows",
                metric="size",
                baseline="the Q4 table",
                pass_threshold="10 gigs more",
                source_tag="[ASR 00:06]",
                how_to_verify="Look",
            ),
            clm(claim="It is new", source_tag="[CAPTION]", how_to_verify="Look"),
        ],
        entities=[],
        insights=[],
    )
    assert ground_spec(spec, NGRAM)[0].ambiguities == [
        "The source gives no baseline and no pass threshold for the claim 'Speed stays'"
    ]


def test_the_ambiguities_of_the_model_stay_first_with_no_repeat_and_no_placeholder():
    spec = make_spec(
        ambiguities=["The runner is not named", "none", "The source gives no steps"],
        content_type="explainer",
        **BARE,
    )
    assert ground_spec(spec, NGRAM)[0].ambiguities == [
        "The runner is not named",
        "The source gives no steps",
    ]


def test_two_spellings_become_one_entity_with_the_on_screen_name_and_lower_confidence():
    spec = make_spec(
        entities=[
            ent(
                type="product",
                name="Kwinn 4",
                variants=["Qwen 4", "Quen 4"],
                confidence="high",
                source_tag="[ASR 00:01]",
            )
        ],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, NGRAM)
    entity = grounded.entities[0]
    assert (entity.name, entity.variants, entity.confidence) == ("Qwen 4", ["Kwinn 4"], "med")
    assert entity.source_tag == "[OCR f2]"
    assert grounded.ambiguities == [
        "The evidence spells one name in more than one way: 'Qwen 4' and 'Kwinn 4'"
    ]


def test_an_entity_that_is_a_variant_of_another_entity_joins_it():
    spec = make_spec(
        entities=[
            ent(
                type="product",
                name="Qwen 4",
                variants=["Kwinn 4"],
                confidence="med",
                source_tag="[OCR f2]",
            ),
            ent(type="product", name="Kwinn 4", confidence="high", source_tag="[ASR 00:01]"),
        ],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, NGRAM)
    assert [(e.name, e.variants, e.confidence) for e in grounded.entities] == [
        ("Qwen 4", ["Kwinn 4"], "low")
    ]


def test_an_entity_with_one_spelling_keeps_its_confidence():
    spec = make_spec(
        entities=[
            ent(
                type="product",
                name="Qwen 4",
                variants=["Quen 4", "qwen4"],
                confidence="high",
                source_tag="[OCR f2]",
            )
        ],
        claims=[],
        insights=[],
    )
    grounded, _ = ground_spec(spec, NGRAM)
    assert (grounded.entities[0].variants, grounded.entities[0].confidence) == ([], "high")
    assert grounded.ambiguities == []
