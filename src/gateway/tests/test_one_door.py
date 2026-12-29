import pytest

from config.fakes import fake_settings
from gateway import transport
from gateway.fakes import FakeProvider
from gateway.llm import MissingKey, Recorded, build_provider
from gateway.transport import ConnectError, ResponseError, TimeoutException

pytestmark = pytest.mark.req("RS-25")


def test_recorded_wraps_any_provider_and_notes_the_model() -> None:
    door = Recorded(FakeProvider(["x"]))
    assert door.complete("p").text == "x"
    assert door.models == ["fake-model"]


def test_the_door_gives_the_error_classes_of_the_clients() -> None:
    assert issubclass(ConnectError, Exception)
    assert issubclass(TimeoutException, Exception)
    assert issubclass(ResponseError, Exception)


def test_a_missing_key_is_a_setup_error_with_no_default() -> None:
    settings = fake_settings()
    with pytest.raises(MissingKey):
        build_provider(settings, openrouter=True)


def test_the_list_of_the_pulled_models_has_a_time_limit(monkeypatch) -> None:
    limits: list[float | None] = []

    class Listed:
        models: tuple = ()

    class Client:
        def __init__(self, timeout: float | None = None) -> None:
            limits.append(timeout)

        def list(self) -> Listed:
            return Listed()

    monkeypatch.setattr(transport.ollama, "Client", Client)
    assert transport.pulled_models() == []
    assert limits == [transport.LIST_TIMEOUT_S]
    assert 0 < transport.LIST_TIMEOUT_S <= 30
