
import httpx
import pytest

from gateway.llm import (
    FallbackProvider,
    OllamaProvider,
)
from gateway.openrouter import STATUS_REASONS, OpenRouterProvider

pytestmark = pytest.mark.req("RS-08")

KEY = "sk-secret-123"
CONTEXT = 9000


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
        (404, f"OpenRouter status 404: {STATUS_REASONS[404]}"),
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


def ok(request):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        },
    )


def test_fallback_primary_ok_not_degraded():
    result = fallback(ok).complete("p")
    assert result.text == "hi"
    assert result.degraded is False
