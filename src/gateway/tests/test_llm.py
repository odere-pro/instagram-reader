import base64
import json
from pathlib import Path

import httpx
import pytest

from config.fakes import fake_settings
from gateway.llm import (
    MAX_OUTPUT_TOKENS,
    FallbackProvider,
    LlmResult,
    OllamaProvider,
    OpenRouterProvider,
    ProviderError,
    build_provider,
)

pytestmark = pytest.mark.req("RS-08")

KEY = "sk-secret-123"
CONTEXT = 9000
SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}}


class FakeOllama:
    def __init__(self, fail=False, parts=("lo", "cal")):
        self.calls = []
        self.fail = fail
        self.parts = parts
        self.sent = 0

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("down")
        return self.stream()

    def stream(self):
        for part in self.parts:
            self.sent += 1
            yield {"message": {"content": part}, "done": False}
        yield {
            "message": {"content": ""},
            "done": True,
            "prompt_eval_count": 4,
            "eval_count": 5,
        }


def router(handler, model="m/x"):
    return OpenRouterProvider(model, KEY, transport=httpx.MockTransport(handler))


def ok(request):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        },
    )


def test_openrouter_request_shape(tmp_path: Path):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return ok(request)

    image = tmp_path / "f.jpg"
    image.write_bytes(b"abc")
    result = router(handler).complete("p", SCHEMA, [image])
    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["auth"] == f"Bearer {KEY}"
    assert seen["body"]["temperature"] == 0
    assert seen["body"]["max_tokens"] == MAX_OUTPUT_TOKENS
    assert seen["body"]["model"] == "m/x"
    assert seen["body"]["response_format"]["type"] == "json_schema"
    assert seen["body"]["response_format"]["json_schema"]["schema"] == SCHEMA
    content = seen["body"]["messages"][0]["content"]
    url = next(c for c in content if c["type"] == "image_url")["image_url"]["url"]
    assert url == "data:image/jpeg;base64," + base64.b64encode(b"abc").decode()
    assert result == LlmResult("hi", "m/x", 7, 3, result.latency_ms, False)


@pytest.mark.parametrize(("required", "strict"), [(["a", "b"], True), (["a"], False)])
def test_openrouter_asks_for_a_strict_answer_only_when_each_field_is_required(required, strict):
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return ok(request)

    part = {"type": "object", "properties": {"a": {}, "b": {}}, "required": required}
    router(handler).complete("p", {"type": "object", "properties": {}, "$defs": {"Part": part}})
    assert seen["body"]["response_format"]["json_schema"]["strict"] is strict


def test_openrouter_no_schema_no_response_format():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return ok(request)

    router(handler).complete("p")
    assert "response_format" not in seen["body"]


def test_ollama_call(tmp_path: Path):
    client = FakeOllama()
    image = tmp_path / "f.png"
    image.write_bytes(b"x")
    result = OllamaProvider("g", client, num_ctx=CONTEXT).complete("p", SCHEMA, [image])
    call = client.calls[0]
    assert call["model"] == "g"
    assert call["format"] == SCHEMA
    assert call["options"] == {
        "temperature": 0,
        "seed": 0,
        "num_predict": MAX_OUTPUT_TOKENS,
        "num_ctx": CONTEXT,
    }
    assert call["stream"] is True
    assert call["think"] is False
    assert call["messages"][0]["content"] == "p"
    assert call["messages"][0]["images"] == [str(image)]
    assert (result.text, result.input_tokens, result.output_tokens) == ("local", 4, 5)
    assert result.degraded is False


def test_fallback_on_exception():
    def handler(request):
        raise httpx.ConnectError("boom")

    result = fallback(handler).complete("p")
    assert result.text == "local"
    assert result.degraded is True


def test_fallback_on_non_2xx():
    def handler(request):
        return httpx.Response(500, text="err")

    result = fallback(handler).complete("p")
    assert result.degraded is True


def test_fallback_primary_ok_not_degraded():
    result = fallback(ok).complete("p")
    assert result.text == "hi"
    assert result.degraded is False


def test_error_hides_key():
    def handler(request):
        return httpx.Response(401, text=f"bad {KEY}")

    with pytest.raises(Exception) as info:
        router(handler).complete("p")
    assert KEY not in str(info.value)
    assert KEY not in repr(info.value)


def test_the_local_model_is_the_default_also_with_a_key():
    keyed = fake_settings(openrouter_api_key=KEY)
    assert isinstance(build_provider(fake_settings()), OllamaProvider)
    assert isinstance(build_provider(keyed), OllamaProvider)
    assert isinstance(build_provider(keyed, openrouter=False), OllamaProvider)


def test_openrouter_on_request_with_a_key():
    provider = build_provider(fake_settings(openrouter_api_key=KEY), openrouter=True)
    assert isinstance(provider, FallbackProvider)
    assert isinstance(provider.primary, OpenRouterProvider)
    assert isinstance(provider.fallback, OllamaProvider)


def test_openrouter_on_request_with_no_key_is_refused():
    from gateway.llm import MissingKey

    for settings in (fake_settings(), fake_settings(openrouter_api_key="")):
        with pytest.raises(MissingKey):
            build_provider(settings, openrouter=True)


def test_repr_hides_key():
    assert KEY not in repr(router(ok))


def test_ollama_answer_keeps_a_line_break():
    client = FakeOllama(parts=('{"a":', "\n", '"b"}'))
    assert OllamaProvider("g", client, num_ctx=CONTEXT).complete("p", SCHEMA).text == '{"a":\n"b"}'


def test_ollama_stops_a_white_space_runaway_early():
    client = FakeOllama(parts=('{"a":', *[" \n" * 8] * 50, '"b"}'))
    result = OllamaProvider("g", client, num_ctx=CONTEXT).complete("p", SCHEMA)
    assert result.text.startswith('{"a":')
    assert '"b"' not in result.text
    assert client.sent < 12


def test_recorded_provider_remembers_each_model_and_the_fallback():
    from gateway.llm import LlmResult, Recorded

    class Two:
        def __init__(self):
            self.results = [
                LlmResult("a", "m1", 1, 1, 1),
                LlmResult("b", "m2", 1, 1, 1, degraded=True),
                LlmResult("c", "m1", 1, 1, 1),
            ]

        def complete(self, prompt, schema=None, images=()):
            return self.results.pop(0)

    recorded = Recorded(Two())
    assert recorded.complete("p").text == "a"
    assert recorded.degraded is False
    recorded.complete("p")
    recorded.complete("p")
    assert recorded.models == ["m1", "m2"]
    assert recorded.degraded is True


def status_handler(status: int, calls: list[int] | None = None):
    def handler(request):
        if calls is not None:
            calls.append(status)
        return httpx.Response(status, text=f"body {KEY}")

    return handler


def fallback(handler) -> FallbackProvider:
    return FallbackProvider(router(handler), OllamaProvider("g", FakeOllama(), num_ctx=CONTEXT))


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (401, "OpenRouter status 401: the key is not valid"),
        (402, "OpenRouter status 402: the account has no credit"),
        (403, "OpenRouter status 403: the key has no access to the model"),
        (404, "OpenRouter status 404: the model is not found"),
        (429, "OpenRouter status 429: the rate limit is reached"),
        (500, "OpenRouter status 500: the provider has an error"),
        (503, "OpenRouter status 503: the provider has an error"),
        (418, "OpenRouter status 418"),
    ],
)
def test_fallback_keeps_the_reason_for_each_status(status: int, reason: str):
    provider = fallback(status_handler(status))
    assert provider.complete("p").degraded is True
    assert provider.reasons == [reason]
    assert KEY not in "".join(provider.reasons)


def test_fallback_reason_for_a_timeout_and_for_no_connection():
    def slow(request):
        raise httpx.ReadTimeout("slow")

    def dead(request):
        raise httpx.ConnectError(f"no route {KEY}")

    provider = fallback(slow)
    provider.complete("p")
    assert provider.reasons == ["OpenRouter did not answer in time"]
    provider = fallback(dead)
    provider.complete("p")
    assert provider.reasons == ["OpenRouter cannot be reached"]


def test_fallback_reason_for_an_unknown_error_is_its_type_only():
    class Odd:
        def complete(self, prompt, schema=None, images=()):
            raise KeyError(f"secret {KEY}")

    provider = FallbackProvider(Odd(), OllamaProvider("g", FakeOllama(), num_ctx=CONTEXT))
    provider.complete("p")
    assert provider.reasons == ["KeyError"]


def test_fallback_lists_a_repeated_reason_one_time():
    provider = fallback(status_handler(429))
    provider.complete("p")
    provider.complete("p")
    assert provider.reasons == ["OpenRouter status 429: the rate limit is reached"]


@pytest.mark.parametrize("status", [401, 402, 403, 404])
def test_fallback_stops_asking_after_a_failure_that_cannot_heal(status: int):
    calls: list[int] = []
    provider = fallback(status_handler(status, calls))
    for _ in range(3):
        assert provider.complete("p").degraded is True
    assert calls == [status]


@pytest.mark.parametrize("status", [429, 500])
def test_fallback_asks_again_after_a_failure_that_can_heal(status: int):
    calls: list[int] = []
    provider = fallback(status_handler(status, calls))
    for _ in range(3):
        provider.complete("p")
    assert calls == [status, status, status]


def test_recorded_gives_the_fallback_reasons():
    from gateway.llm import Recorded

    recorded = Recorded(fallback(status_handler(401)))
    assert recorded.fallback_reasons == []
    recorded.complete("p")
    assert recorded.fallback_reasons == ["OpenRouter status 401: the key is not valid"]
    assert Recorded(OllamaProvider("g", FakeOllama(), num_ctx=CONTEXT)).fallback_reasons == []


def test_ollama_stops_a_repeated_word_runaway_early():
    client = FakeOllama(parts=('{"a": "', *["entities_list_"] * 300, '"}'))
    result = OllamaProvider("g", client, num_ctx=CONTEXT).complete("p", SCHEMA)
    assert result.text.startswith('{"a": "')
    assert client.sent < 40


def test_ollama_keeps_a_long_answer_with_no_repeat():
    parts = tuple(f'"item {number} of the list", ' for number in range(200))
    client = FakeOllama(parts=("[", *parts, '"end"]'))
    result = OllamaProvider("g", client, num_ctx=CONTEXT).complete("p", SCHEMA)
    assert result.text.endswith('"end"]')


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        "oops",
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": "hi"}}], "usage": [1]},
    ],
)
def test_openrouter_reply_with_another_shape_is_a_provider_error(body):
    provider = router(lambda request: httpx.Response(200, json=body))
    with pytest.raises(ProviderError) as caught:
        provider.complete("p")
    assert str(caught.value) == "OpenRouter reply malformed"
