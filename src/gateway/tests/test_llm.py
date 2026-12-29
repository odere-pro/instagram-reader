import base64
import json
from pathlib import Path

import httpx
import pytest

from config.fakes import fake_settings
from config.settings import MAX_OUTPUT_TOKENS
from gateway.llm import (
    FallbackProvider,
    OllamaProvider,
    build_provider,
)
from gateway.openrouter import OpenRouterProvider, ProviderError
from gateway.ports import LlmResult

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
    part["additionalProperties"] = False
    router(handler).complete("p", {**part, "$defs": {"Part": part}})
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
    from gateway.llm import Recorded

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
