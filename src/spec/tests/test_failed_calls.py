import logging

import httpx
import ollama
import pytest

from kernel.models import CommentNote, Evidence
from spec.extract import ATTEMPTS, extract_spec
from spec.fakes import EVIDENCE, NAME_SCHEMA, FakeProvider, ent, make_spec
from spec.prompt import build_prompt

pytestmark = pytest.mark.req("RS-10")

LOST = [
    ConnectionError("down"),
    TimeoutError("slow"),
    httpx.ReadTimeout("slow"),
    httpx.ConnectError("down"),
    ollama.ResponseError("bad", 500),
    RuntimeError("OpenRouter status 500"),
    ValueError("the reply stops in the middle"),
]
PACK = Evidence(
    text="<evidence>\n[CAPTION] A lamp by Mira Voss\n[COMMENT 1] It costs 45 dollars.\n</evidence>",
    tags=["[CAPTION]", "[COMMENT 1]"],
)
NOTE = CommentNote(kind="correction", text="It costs 45 dollars.", source_tag="[COMMENT 1]")


class Failing(FakeProvider):
    def __init__(self, answers, errors, kinds=()):
        super().__init__(answers, kinds)
        self.errors = errors

    def complete(self, prompt, schema=None, images=()):
        kind = "name" if schema["title"] == NAME_SCHEMA else schema["title"]
        turn = len(self.name_calls if kind == "name" else self.calls)
        error = self.errors.get((kind, turn))
        if error is None:
            return super().complete(prompt, schema, images)
        (self.name_calls if kind == "name" else self.calls).append((prompt, schema))
        raise error


@pytest.mark.parametrize("error", LOST, ids=lambda error: type(error).__name__)
def test_a_failed_fill_call_keeps_the_first_answer(error):
    first = make_spec(data_to_collect=[])
    provider = Failing([first.model_dump_json()], {("Spec", 1): error})
    assert extract_spec(EVIDENCE, provider) == first
    assert len(provider.calls) == 2


def test_a_failed_second_fill_call_keeps_the_list_that_the_first_one_filled():
    first = make_spec(research_questions=[], data_to_collect=[])
    second = make_spec(data_to_collect=[])
    answers = [first.model_dump_json(), second.model_dump_json()]
    provider = Failing(answers, {("Spec", 2): TimeoutError("slow")})
    assert extract_spec(EVIDENCE, provider) == second


@pytest.mark.req("RS-41")
@pytest.mark.parametrize("error", LOST, ids=lambda error: type(error).__name__)
def test_a_failed_name_call_keeps_the_spec_and_the_comment_notes(error):
    notes = '{"comment_notes": [' + NOTE.model_dump_json() + "]}"
    provider = Failing([make_spec().model_dump_json(), notes], {("name", 0): error})
    assert extract_spec(PACK, provider) == make_spec(comment_notes=[NOTE])


@pytest.mark.req("RS-41")
def test_a_failed_name_call_keeps_the_names_before_it():
    two = Evidence(
        text="<evidence>\n[CAPTION] A lamp by Mira Voss, sold in Brevik Bay\n</evidence>",
        tags=["[CAPTION]"],
    )
    answer = make_spec(entities=[]).model_dump_json()
    provider = Failing([answer], {("name", 1): TimeoutError("slow")}, ['{"kind": "person"}'])
    assert [entity.name for entity in extract_spec(two, provider).entities] == ["Mira Voss"]


@pytest.mark.req("RS-38")
@pytest.mark.parametrize("error", LOST, ids=lambda error: type(error).__name__)
def test_a_failed_comment_call_keeps_the_spec(error):
    person = ent(type="person", name="Mira Voss", source_tag="[CAPTION]", confidence="high")
    first = make_spec(entities=[person])
    provider = Failing([first.model_dump_json()], {("CommentAnswer", 1): error})
    assert extract_spec(PACK, provider) == first


def test_a_failed_first_call_is_still_an_error():
    with pytest.raises(ConnectionError):
        extract_spec(EVIDENCE, Failing([], {("Spec", 0): ConnectionError("down")}))


class Kept(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def test_a_failed_later_call_leaves_a_line_in_the_log_with_no_text_of_the_error():
    first = make_spec(data_to_collect=[])
    provider = Failing([first.model_dump_json()], {("Spec", 1): TimeoutError("private text")})
    log, kept = logging.getLogger("reel2spec"), Kept()
    log.addHandler(kept)
    try:
        extract_spec(EVIDENCE, provider)
    finally:
        log.removeHandler(kept)
    assert kept.lines == ["a later model call failed, the answer so far stays: TimeoutError"]


def test_each_try_sends_another_prompt_with_the_same_words():
    provider = FakeProvider([*["bad"] * (ATTEMPTS - 1), make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompts = [prompt for prompt, _ in provider.calls]
    assert len(set(prompts)) == ATTEMPTS
    assert prompts[:2] == [build_prompt(EVIDENCE, False), build_prompt(EVIDENCE, True)]
    note = build_prompt(EVIDENCE, True).removeprefix(build_prompt(EVIDENCE, False))
    assert prompts[-1] == build_prompt(EVIDENCE, False) + note * (ATTEMPTS - 1)


def test_the_second_fill_call_for_the_same_list_sends_another_prompt():
    first = make_spec(data_to_collect=[]).model_dump_json()
    provider = FakeProvider([first, "bad", make_spec().model_dump_json()])
    assert extract_spec(EVIDENCE, provider) == make_spec()
    _, one, two = (prompt for prompt, _ in provider.calls)
    assert one == build_prompt(EVIDENCE, False, ("data_to_collect",))
    assert two.startswith(one) and two != one
