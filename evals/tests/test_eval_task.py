import asyncio
import json
import threading
from functools import partial

import pytest

pytest.importorskip("devkit_evals.runner")

from devkit_evals.cases import Case
from devkit_evals.selection import Selection

from config.settings import load_settings
from evals import task
from evals.stopping import StoppingClient, TimeIsOver
from evals.support import Answer
from gateway.llm import OllamaProvider
from gateway.openrouter import OpenRouterProvider
from gateway.ports import LlmResult
from kernel.models import Spec
from spec import prompt as spec

pytestmark = pytest.mark.req("RS-16")

CONTEXT = 9000
SPEC = {
    "one_line_summary": "s",
    "caveat": "Caveat.",
    "problem": "Problem.",
    "solution": "Solution.",
    "proof": "spoken_only",
    "proof_note": "",
    "terms": [],
    "prerequisites": [],
    "steps": [],
    "expected_result": "",
    "flow": [],
    "links": [],
    "examples": [],
    "comment_notes": [],
    "testable_now": False,
    "blocker": "the source gives no testable claim and no example",
    "facts": [],
    "insights": [],
    "language": "en",
    "content_type": "other",
    "ad_disclosed": None,
    "entities": [],
    "claims": [],
    "research_questions": [],
    "data_to_collect": [],
    "ambiguities": [],
    "next_actions": [],
}


class FakeProvider:
    def __init__(self):
        self.prompts = []

    def complete(self, prompt, schema=None, images=()):
        self.prompts.append(prompt)
        return LlmResult(json.dumps(SPEC), "fake", 1, 1, 1)


def make_case():
    return Case(
        id="c1",
        tags=("sparse",),
        split="dev",
        expected={},
        input={"evidence": "<evidence>\n[CAPTION] hi\n</evidence>", "tags": ["[CAPTION]"]},
    )


def test_prompt_version_is_the_app_value():
    assert task.PROMPT_VERSION is spec.PROMPT_VERSION


def test_run_returns_spec_json_from_provider_of_selected_model():
    seen = []
    provider = FakeProvider()

    def build(ref):
        seen.append(ref)
        return provider

    selection = Selection(chain=None, refs=("some-ref",))
    traced = asyncio.run(task.run(make_case(), selection, build))
    assert seen == ["some-ref"]
    assert Answer.model_validate_json(traced.output).spec == Spec.model_validate(SPEC)
    assert [call.model for call in traced.calls] == ["fake"]
    assert traced.calls[0].input_tokens == 1
    assert "[CAPTION] hi" in provider.prompts[0]


def test_run_falls_to_next_model_of_chain():
    class Broken:
        def complete(self, prompt, schema=None, images=()):
            raise RuntimeError("down")

    ok = FakeProvider()
    selection = Selection(chain=1, refs=("a", "b"), limits=(5.0,), total_s=20.0)
    traced = asyncio.run(
        task.run(make_case(), selection, lambda ref: Broken() if ref == "a" else ok)
    )
    assert Answer.model_validate_json(traced.output).spec.content_type == "other"
    assert [call.degraded for call in traced.calls] == [True]


def test_run_gives_empty_output_when_no_model_answers():
    class Broken:
        def complete(self, prompt, schema=None, images=()):
            raise RuntimeError("down")

    selection = Selection(chain=None, refs=("a",))
    traced = asyncio.run(task.run(make_case(), selection, lambda ref: Broken()))
    assert traced.output == ""
    assert traced.calls == ()


def test_single_model_run_gets_a_long_time_limit():
    single = task.with_time(Selection(chain=None, refs=("a",)))
    assert single.total_s == task.SINGLE_MODEL_TOTAL_S
    chain = Selection(chain=1, refs=("a", "b"), limits=(5.0,), total_s=20.0)
    assert task.with_time(chain) is chain


def test_run_applies_the_evidence_checks_of_the_app():
    answer = {
        **SPEC,
        "facts": [
            {"kind": "number", "name": "n", "value": "77", "unit": "", "source_tag": "[CAPTION]"}
        ],
    }

    class WithFact:
        def complete(self, prompt, schema=None, images=()):
            return LlmResult(json.dumps(answer), "fake", 1, 1, 1)

    selection = Selection(chain=None, refs=("some-ref",))
    traced = asyncio.run(task.run(make_case(), selection, lambda ref: WithFact()))
    assert Answer.model_validate_json(traced.output).spec.facts == []


def test_a_ref_with_no_slash_is_a_local_model():
    assert isinstance(task.default_provider("tiny:1"), OllamaProvider)
    assert isinstance(task.default_provider("maker/tiny"), OpenRouterProvider)


def test_the_output_holds_the_raw_facts_and_names_a_fallback():
    fact = {"kind": "number", "name": "n", "value": "77", "unit": "", "source_tag": "[CAPTION]"}

    class Down:
        def complete(self, prompt, schema=None, images=()):
            raise RuntimeError("down")

    class WithFact:
        def complete(self, prompt, schema=None, images=()):
            return LlmResult(json.dumps({**SPEC, "facts": [fact]}), "fake", 1, 1, 1)

    selection = Selection(chain=1, refs=("a", "b"), limits=(5.0,), total_s=20.0)

    def answer(first):
        build = {"a": first, "b": WithFact()}.__getitem__
        return Answer.model_validate_json(
            asyncio.run(task.run(make_case(), selection, build)).output
        )

    fallback = answer(Down())
    assert [f.value for f in fallback.raw_facts] == ["77"]
    assert fallback.spec.facts == []
    assert not fallback.first_model
    assert answer(WithFact()).first_model


LATE = Selection(chain=1, refs=("slow",), total_s=0.05)


def test_a_case_over_its_time_limit_makes_no_more_model_calls():
    release = threading.Event()
    calls = []

    class Slow:
        def complete(self, prompt, schema=None, images=()):
            calls.append(prompt)
            release.wait(timeout=10)
            return LlmResult("no spec", "slow", 1, 1, 1)

    async def one_case():
        traced = await task.run(make_case(), LATE, lambda ref: Slow())
        release.set()
        return traced

    assert asyncio.run(one_case()).output == ""
    assert len(calls) == 1


class FakeStream:
    def __init__(self, stop=None):
        self.stop = stop
        self.sent = 0
        self.closed = False

    def __iter__(self):
        return self

    def __next__(self):
        if self.sent == 5:
            raise StopIteration
        self.sent += 1
        if self.stop is not None and self.sent == 2:
            self.stop.set()
        return {"message": {"content": "word "}, "prompt_eval_count": 1, "eval_count": 1}

    def close(self):
        self.closed = True


class FakeClient:
    def __init__(self, stream):
        self.stream = stream
        self.timeouts = []

    def connect(self, timeout):
        self.timeouts.append(timeout)
        return self

    def chat(self, **kwargs):
        return self.stream


def test_the_answer_of_a_local_model_ends_when_the_time_is_over():
    stop = threading.Event()
    stream = FakeStream(stop)
    client = StoppingClient(stop, 30.0, FakeClient(stream).connect)
    with pytest.raises(TimeIsOver):
        OllamaProvider("tiny:1", client, num_ctx=CONTEXT).complete("p")
    assert stream.sent == 2
    assert stream.closed


def test_the_local_model_gets_only_the_time_that_is_left():
    clock = iter([100.0, 100.0, 125.0, 140.0])
    client = FakeClient(FakeStream())
    timed = StoppingClient(threading.Event(), 30.0, client.connect, lambda: next(clock))
    assert OllamaProvider("tiny:1", timed, num_ctx=CONTEXT).complete("p").text == "word " * 5
    client.stream = FakeStream()
    OllamaProvider("tiny:1", timed, num_ctx=CONTEXT).complete("p")
    assert client.timeouts == [30.0, 5.0]
    with pytest.raises(TimeIsOver):
        OllamaProvider("tiny:1", timed, num_ctx=CONTEXT).complete("p")


def test_the_eval_sends_the_context_size_of_the_settings(monkeypatch):
    sent = []

    class Client(FakeClient):
        def chat(self, **kwargs):
            sent.append(kwargs["options"]["num_ctx"])
            return super().chat(**kwargs)

    client = Client(FakeStream())
    monkeypatch.setattr(task, "StoppingClient", partial(StoppingClient, connect=client.connect))
    task.default_provider("tiny:1").complete("p")
    assert sent == [load_settings().ollama_num_ctx]


def test_the_default_local_provider_stops_with_the_case():
    stop = threading.Event()
    stop.set()
    with pytest.raises(TimeIsOver):
        task.default_provider("tiny:1", stop).complete("p")
