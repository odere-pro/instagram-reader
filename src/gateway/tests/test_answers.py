import httpx
import pytest

from config.fakes import fake_settings
from gateway import llm
from gateway.fakes import FakeProvider
from gateway.llm import (
    FallbackProvider,
    build_provider,
)
from gateway.openrouter import OpenRouterProvider, ProviderError

pytestmark = pytest.mark.req("RS-08")

SCHEMA = {
    "type": "object",
    "properties": {"a": {"type": "string"}},
    "required": ["a"],
    "additionalProperties": False,
}
GOOD = '{"a": "b"}'


def router(text: object, finish: object = "stop", usage: object = None, calls: list | None = None):
    def handler(request):
        if calls is not None:
            calls.append(request)
        choice = {"message": {"content": text}, "finish_reason": finish}
        return httpx.Response(200, json={"choices": [choice], "usage": usage})

    return OpenRouterProvider("m/x", "k", transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    ("text", "finish", "reason"),
    [
        ("", "error", "OpenRouter stopped with an error"),
        ("half an ans", "error", "OpenRouter stopped with an error"),
        ("half an ans", "length", "OpenRouter cut the answer at the token limit"),
        ("", "content_filter", "OpenRouter held the answer back"),
        ("", "stop", "OpenRouter gave an empty answer"),
        (" \n", None, "OpenRouter gave an empty answer"),
    ],
)
def test_a_cut_or_failed_answer_goes_to_the_local_model(text, finish, reason) -> None:
    with pytest.raises(ProviderError, match=reason):
        router(text, finish).complete("p")
    provider = FallbackProvider(router(text, finish), FakeProvider(["local"]))
    result = provider.complete("p")
    assert (result.text, result.degraded) == ("local", True)
    assert provider.reasons == [reason]


@pytest.mark.parametrize("finish", ["stop", None, "end_turn"])
def test_a_whole_answer_stays(finish) -> None:
    assert router("hi", finish).complete("p").text == "hi"


@pytest.mark.parametrize(
    "usage", [None, {}, {"prompt_tokens": None, "completion_tokens": None}]
)
def test_an_answer_with_no_token_counts_is_good(usage) -> None:
    result = router("hi", usage=usage).complete("p")
    assert (result.text, result.input_tokens, result.output_tokens) == ("hi", 0, 0)


@pytest.mark.parametrize("bad", ["no json", '{"a": 1}', "{}", '{"a": "b", "c": 1}', "[]"])
def test_an_answer_that_breaks_the_schema_goes_to_the_local_model(bad: str) -> None:
    calls: list = []
    local = FakeProvider([GOOD])
    provider = FallbackProvider(router(bad, calls=calls), local)
    result = provider.complete("p", SCHEMA)
    assert (result.text, result.degraded) == (GOOD, True)
    assert (len(calls), len(local.calls)) == (1, 1)
    assert provider.reasons == ["OpenRouter gave an answer that breaks the schema"]


def test_an_answer_that_fits_the_schema_stays() -> None:
    result = FallbackProvider(router(GOOD), FakeProvider([])).complete("p", SCHEMA)
    assert (result.text, result.degraded) == (GOOD, False)


def test_a_free_text_answer_needs_no_schema() -> None:
    assert FallbackProvider(router("words"), FakeProvider([])).complete("p").text == "words"


def test_the_local_model_gets_the_time_limit_of_the_settings(monkeypatch) -> None:
    seen: list = []

    class Stuck:
        def __init__(self, timeout=None) -> None:
            seen.append(timeout)

        def chat(self, **kwargs):
            raise httpx.ReadTimeout("no answer")

    monkeypatch.setattr(llm.ollama, "Client", Stuck)
    provider = build_provider(fake_settings(ollama_timeout_s=7))
    with pytest.raises(httpx.ReadTimeout):
        provider.complete("p")
    assert seen == [7]
