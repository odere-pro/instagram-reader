import json
from pathlib import Path

import httpx
import pytest

from gateway.fakes import FakeProvider
from gateway.llm import OllamaProvider
from gateway.openrouter import OpenRouterProvider
from gateway.ports import LlmResult, Provider

pytestmark = pytest.mark.req("RS-25")

SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}}


class OllamaStub:
    def chat(self, **kwargs):
        yield {"message": {"content": "answer"}, "done": False}
        yield {
            "message": {"content": ""},
            "done": True,
            "prompt_eval_count": 4,
            "eval_count": 5,
        }


def reply(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": "answer"}}],
            "usage": {"prompt_tokens": 4, "completion_tokens": 5},
        },
    )


@pytest.fixture(params=["fake", "openrouter", "ollama"])
def provider(request: pytest.FixtureRequest) -> Provider:
    if request.param == "fake":
        return FakeProvider(["answer"])
    if request.param == "openrouter":
        return OpenRouterProvider("m/x", "k", transport=httpx.MockTransport(reply))
    return OllamaProvider("m:1", client=OllamaStub(), num_ctx=9000)


def test_complete_gives_an_llm_result(provider: Provider) -> None:
    result = provider.complete("prompt", SCHEMA)
    assert isinstance(result, LlmResult)
    assert result.text == "answer"
    assert result.model
    assert result.input_tokens >= 0
    assert result.output_tokens >= 0
    assert result.degraded is False


def test_complete_takes_images(provider: Provider, tmp_path: Path) -> None:
    image = tmp_path / "f.jpg"
    image.write_bytes(b"jpg")
    assert provider.complete("prompt", None, [image]).text == "answer"


def test_the_fake_records_calls_and_replays_answers(tmp_path: Path) -> None:
    fake = FakeProvider(["one", LlmResult("two", "m", 1, 2, 3), RuntimeError("down")])
    assert fake.complete("a").text == "one"
    assert fake.complete("b", SCHEMA).model == "m"
    with pytest.raises(RuntimeError):
        fake.complete("c")
    assert [call["prompt"] for call in fake.calls] == ["a", "b", "c"]
    assert fake.calls[1]["schema"] == SCHEMA
    assert json.dumps(fake.calls[0]["images"]) == "[]"
