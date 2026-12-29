import json

import pytest

from gateway.shape import CutAnswer
from kernel.models import Evidence, Term, TermStatus
from spec.definitions import DEFINITION_NOTE, settled_terms
from spec.extract import extract_spec
from spec.fakes import FakeProvider, make_spec

pytestmark = pytest.mark.req("RS-36")

SCREEN = [
    ("[OCR f1]", "Atrellisisthe | sturdyplant"),
    ("[OCR f1]", "helpsittoclimb | wires,"),
    ("[OCR f1]", "poles, clips."),
    ("[OCR f2]", "A trellis is the fra | that"),
    ("[OCR f2]", "helps it to climb wi"),
    ("[OCR f3]", "A trellis is the framen | a sturdy plant that"),
    ("[OCR f4]", "Atrellisistheframe"),
    ("[OCR f5]", "helps it to climb | with wires,"),
    ("[FRAME f1]", "A trellis is the plant that helps it to climb wires, poles, clips."),
]
WRONG = "The plant that helps it to climb wires, poles, clips."
LINES = [
    "a trellis is the frame [...] a sturdy plant that",
    "helps it to climb with [...] wires,",
    "poles, clips.",
]
RIGHT = "The frame \u2026 a sturdy plant that helps it to climb with \u2026 wires, poles, clips."


def evidence(rows=SCREEN) -> Evidence:
    lines = [f"{tag} {text}" for tag, text in rows]
    tags = list(dict.fromkeys(tag for tag, _ in rows))
    return Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)


def term(definition: str = WRONG, tag: str = "[FRAME f1]", name: str = "trellis") -> Term:
    status: TermStatus = "defined" if definition else "not_defined"
    return Term(status=status, term=name, definition=definition, source_tag=tag)


def answer(*lines: str) -> str:
    return json.dumps({"lines": lines})


def test_a_definition_that_the_screen_contradicts_is_read_again() -> None:
    provider = FakeProvider([answer(*LINES)])
    made = settled_terms([term()], evidence(), provider)
    assert made == [term(RIGHT, "[OCR f3]")]


def test_the_second_call_gets_the_best_part_of_each_line_and_no_frame_note() -> None:
    provider = FakeProvider([answer(*LINES)])
    settled_terms([term()], evidence(), provider)
    prompt = provider.calls[0][0]
    assert prompt.startswith(DEFINITION_NOTE)
    assert "a trellis is the framen [...] a sturdy plant that\nhelps it to climb" in prompt
    assert "[...] with wires,\npoles, clips.\n</lines>" in prompt
    assert "[FRAME" not in prompt and "is the plant" not in prompt


@pytest.mark.parametrize(
    "text",
    [
        answer(WRONG),
        answer(),
        answer(LINES[0], LINES[1], "poles, clips. It also keeps the slugs away"),
        answer(LINES[0].replace("[...]", "around"), *LINES[1:]),
        answer("a trellis is the plant [...] a sturdy plant that", *LINES[1:]),
        "no json",
    ],
    ids=["same mistake", "empty", "added words", "guessed words", "other word", "bad answer"],
)
def test_a_second_answer_that_the_screen_does_not_hold_leaves_the_term_open(text: str) -> None:
    made = settled_terms([term()], evidence(), FakeProvider([text]))
    assert made == [term("")]


def test_a_text_that_no_person_covers_at_the_end_keeps_its_whole_line() -> None:
    rows = [
        ("[OCR f1]", "A trellis is the fra"),
        ("[OCR f2]", "A trellis is the frame of a vine."),
        ("[OCR f3]", "A trellis is the frame of | a vine."),
        ("[OCR f3]", "Next topic of the day"),
    ]
    provider = FakeProvider([answer("a trellis is the frame of a vine.")])
    made = settled_terms([term()], evidence(rows), provider)
    assert made[0].definition == "The frame of a vine."


@pytest.mark.parametrize("error", [ConnectionError("down"), CutAnswer(1)])
def test_a_failed_second_call_leaves_the_term_open(error: Exception) -> None:
    class Down:
        def complete(self, prompt, schema=None, images=()):
            raise error

    assert settled_terms([term()], evidence(), Down()) == [term("")]


FULL = [(f"[OCR f{n}]", "A trellis is a new way to grow") for n in (1, 2)]
NATIVE = [("[OCR f1]", "Trellisisanativ"), ("[OCR f2]", "Trellis is a native app")]
ONE = [("[OCR f1]", "A trellis is the fra")]


@pytest.mark.parametrize(
    ("given", "rows"),
    [
        (term(RIGHT), SCREEN),
        (term(""), SCREEN),
        (term(tag="[ASR 00:01]"), SCREEN),
        (term(tag="[CAPTION]"), SCREEN),
        (term(name="hedge"), SCREEN),
        (term(name="²"), SCREEN),
        (term("A method to grow"), FULL),
        (term("A native app"), NATIVE),
        (term(), ONE),
        (term(), []),
    ],
    ids=[
        "agrees",
        "no definition",
        "speech",
        "caption",
        "another term",
        "no letters",
        "nothing covered",
        "glued article",
        "one frame",
        "no screen",
    ],
)
def test_any_other_definition_stays_with_no_call(given: Term, rows) -> None:
    provider = FakeProvider([])
    assert settled_terms([given], evidence(rows), provider) == [given]
    assert provider.calls == []


def test_the_spec_step_settles_a_covered_definition() -> None:
    first = make_spec(terms=[term()]).model_dump_json()
    provider = FakeProvider([first, answer(*LINES)])
    assert extract_spec(evidence(), provider).terms == [term(RIGHT, "[OCR f3]")]
