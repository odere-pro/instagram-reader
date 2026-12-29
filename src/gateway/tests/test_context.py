import ollama
import pytest

from config.fakes import fake_settings
from config.settings import MAX_OUTPUT_TOKENS
from gateway import llm, transport
from gateway.fakes import FakeProvider
from gateway.llm import FallbackProvider, OllamaProvider, build_provider
from gateway.shape import CutAnswer, FullContext

pytestmark = pytest.mark.req("RS-08")

CONTEXT = 9000


class Ended:
    def __init__(self, tokens_in=None, tokens_out=None, reason="stop") -> None:
        self.end = {
            "message": {"content": ""},
            "done": True,
            "done_reason": reason,
            "prompt_eval_count": tokens_in,
            "eval_count": tokens_out,
        }
        self.calls: list[dict] = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        yield {"message": {"content": "half"}, "done": False}
        yield self.end


class Refusing:
    def __init__(self, text: str) -> None:
        self.text = text

    def chat(self, **kwargs):
        raise ollama.ResponseError(self.text, 400)


def local(client) -> OllamaProvider:
    return OllamaProvider("g", client, num_ctx=CONTEXT)


def test_the_app_sends_the_context_size_of_the_settings(monkeypatch) -> None:
    client = Ended(10, 5)
    monkeypatch.setattr(llm.ollama, "Client", lambda timeout=None: client)
    build_provider(fake_settings(ollama_num_ctx=7000)).complete("p")
    assert client.calls[0]["options"]["num_ctx"] == 7000


@pytest.mark.parametrize("tokens_out", [MAX_OUTPUT_TOKENS, None])
def test_an_answer_cut_at_the_output_limit_is_an_error(tokens_out, caplog, monkeypatch) -> None:
    monkeypatch.setattr(llm.LOG, "propagate", True)
    with pytest.raises(CutAnswer, match=f"cut its answer at the limit of {MAX_OUTPUT_TOKENS}"):
        local(Ended(100, tokens_out, "length")).complete("p")
    assert "cut its answer" in caplog.text


def test_a_cut_answer_after_a_fallback_is_an_error_too() -> None:
    provider = FallbackProvider(
        FakeProvider([RuntimeError("down")]), local(Ended(100, MAX_OUTPUT_TOKENS, "length"))
    )
    with pytest.raises(CutAnswer):
        provider.complete("p")


@pytest.mark.parametrize(
    ("tokens_in", "tokens_out", "reason"),
    [
        (CONTEXT, 5, "stop"),
        (CONTEXT - 5, 5, "stop"),
        (CONTEXT - 100, 99, "length"),
        (CONTEXT, MAX_OUTPUT_TOKENS, "length"),
    ],
)
def test_a_full_context_is_an_error_that_names_the_setting(
    tokens_in, tokens_out, reason, caplog, monkeypatch
) -> None:
    monkeypatch.setattr(llm.LOG, "propagate", True)
    with pytest.raises(FullContext, match=f"context of {CONTEXT} tokens"):
        local(Ended(tokens_in, tokens_out, reason)).complete("p")
    assert "ollama_num_ctx" in caplog.text


@pytest.mark.parametrize(
    "text",
    [
        "the input length exceeds the context length",
        "request (9100 tokens) exceeds the available context size (9000 tokens)",
        "input length (9100 tokens) exceeds the model's maximum context length (9000 tokens)",
    ],
)
def test_a_prompt_that_ollama_refuses_as_too_long_is_a_full_context(text: str) -> None:
    with pytest.raises(FullContext):
        local(Refusing(text)).complete("p")


def test_another_error_of_ollama_stays_as_it_is() -> None:
    with pytest.raises(ollama.ResponseError, match="out of memory"):
        local(Refusing("out of memory")).complete("p")


def test_a_whole_answer_that_leaves_room_is_good() -> None:
    result = local(Ended(CONTEXT - 6, 5)).complete("p")
    assert (result.text, result.input_tokens, result.output_tokens) == ("half", CONTEXT - 6, 5)


@pytest.mark.parametrize(
    ("info", "size"),
    [({"tiny.context_length": 4000, "tiny.block_count": 2}, 4000), ({}, 0), (None, 0)],
)
def test_the_door_gives_the_context_that_a_model_can_hold(monkeypatch, info, size) -> None:
    asked: list = []

    class Client:
        def __init__(self, timeout: float | None = None) -> None:
            asked.append(timeout)

        def show(self, model: str) -> ollama.ShowResponse:
            asked.append(model)
            return ollama.ShowResponse(model_info=info)

    monkeypatch.setattr(transport.ollama, "Client", Client)
    assert transport.model_context("tiny:1") == size
    assert asked == [transport.LIST_TIMEOUT_S, "tiny:1"]
