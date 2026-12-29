import pytest

from gateway.fakes import FakeProvider
from gateway.llm import FallbackProvider, Recorded
from gateway.openrouter import ProviderError, status_error

pytestmark = pytest.mark.req("RS-08")

BAD_KEY = "OpenRouter status 401: the key is not valid"
SLOW = "OpenRouter did not answer in time"


def test_each_reel_keeps_its_own_reasons() -> None:
    primary = FakeProvider([ProviderError(SLOW), "good", status_error(429)])
    base = FallbackProvider(primary, FakeProvider(["one", "three"]))
    first = Recorded(base)
    first.complete("p")
    assert first.fallback_reasons == [SLOW]
    second = Recorded(base)
    second.complete("p")
    assert (second.fallback_reasons, second.degraded) == ([], False)
    second.complete("p")
    assert second.fallback_reasons == ["OpenRouter status 429: the rate limit is reached"]


def test_a_lasting_failure_is_also_the_reason_of_the_next_reel() -> None:
    primary = FakeProvider([status_error(401)])
    base = FallbackProvider(primary, FakeProvider(["one", "two"]))
    Recorded(base).complete("p")
    second = Recorded(base)
    assert second.fallback_reasons == []
    second.complete("p")
    assert second.fallback_reasons == [BAD_KEY]
    assert len(primary.calls) == 1


def test_the_log_and_the_reasons_name_the_failure_when_the_local_model_is_down_too(
    caplog, monkeypatch
) -> None:
    from gateway import llm

    monkeypatch.setattr(llm.LOG, "propagate", True)
    dead = FakeProvider([ConnectionError("down")])
    door = Recorded(FallbackProvider(FakeProvider([status_error(401)]), dead))
    with pytest.raises(ConnectionError):
        door.complete("p")
    assert door.fallback_reasons == [BAD_KEY]
    assert BAD_KEY in caplog.text


def test_the_log_never_holds_the_text_of_an_unknown_error(caplog, monkeypatch) -> None:
    from gateway import llm

    monkeypatch.setattr(llm.LOG, "propagate", True)
    primary = FakeProvider([KeyError("private words")])
    Recorded(FallbackProvider(primary, FakeProvider(["x"]))).complete("p")
    assert "KeyError" in caplog.text
    assert "private words" not in caplog.text
