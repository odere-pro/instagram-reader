import json

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from gateway import llm
from gateway.llm import OllamaProvider, local_client
from gateway.openrouter import OpenRouterProvider
from gateway.runlog import safe_trace
from gateway.shape import fits

pytestmark = pytest.mark.req("RS-08")

LOOP = "the cat sat "


class Looping:
    def __init__(self, start: str, unit: str) -> None:
        self.start = start
        self.unit = unit

    def chat(self, **kwargs):
        yield {"message": {"content": self.start}}
        for _ in range(500):
            yield {"message": {"content": self.unit}}


def ask(client, schema=None) -> str:
    return OllamaProvider("g", client, num_ctx=9000).complete("p", schema).text


@pytest.mark.parametrize("unit", [LOOP, "a", "ab"])
def test_a_looping_note_keeps_the_text_before_the_loop(unit: str, caplog, monkeypatch) -> None:
    monkeypatch.setattr(llm.LOG, "propagate", True)
    assert ask(Looping("A slide with a title. ", unit)) == "A slide with a title."
    assert "repeats" in caplog.text


def test_white_space_with_no_end_after_a_note_is_cut() -> None:
    assert ask(Looping("A slide with a title.", " ")) == "A slide with a title."


def test_a_note_with_no_loop_stays_whole() -> None:
    class Plain:
        def chat(self, **kwargs):
            yield {"message": {"content": "Row 1 | 5 GB\nRow 2 | 5 GB\n"}}

    assert ask(Plain()) == "Row 1 | 5 GB\nRow 2 | 5 GB\n"


class Answer(BaseModel):
    flag: bool = False
    size: int = 0
    share: float = 0


@pytest.mark.parametrize("field", ["flag", "size", "share"])
@pytest.mark.parametrize(
    "value",
    ["maybe", "yes", "No", "1", "2", 1, 0, 2, 1.0, 1.5, "1.5", "3", "", " 1 ", True, "on", "1e3"],
)
def test_a_value_fits_exactly_when_pydantic_takes_it(field: str, value: object) -> None:
    text = json.dumps({field: value})
    try:
        Answer.model_validate_json(text)
        good = True
    except ValidationError:
        good = False
    assert fits(text, Answer.model_json_schema()) is good


@pytest.mark.req("RS-19")
def test_the_log_hides_a_field_name_that_the_model_made_up() -> None:
    class Closed(BaseModel):
        model_config = ConfigDict(extra="forbid")
        size: int

    answer = json.loads('{"Private words of the reel": 1}')
    with pytest.raises(ValidationError) as caught:
        Closed.model_validate(answer)
    trace = safe_trace(caught.value)
    assert "Private words" not in trace
    assert "extra_forbidden" in trace and "size: missing" in trace


@pytest.mark.parametrize(("closed", "strict"), [(True, True), (False, False)])
def test_openrouter_asks_for_strict_only_with_a_closed_schema(closed: bool, strict: bool) -> None:
    sent: list[dict] = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    schema: dict = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}
    if closed:
        schema["additionalProperties"] = False
    OpenRouterProvider("m", "k", transport=httpx.MockTransport(handler)).complete("p", schema)
    assert sent[0]["response_format"]["json_schema"]["strict"] is strict


@pytest.mark.req("RS-25")
def test_the_door_gives_the_client_of_the_local_model(monkeypatch) -> None:
    limits: list[float | None] = []
    monkeypatch.setattr(llm.ollama, "Client", lambda timeout=None: limits.append(timeout))
    local_client(timeout=3)
    assert limits == [3]


def test_openrouter_gets_only_a_provider_that_keeps_no_data() -> None:
    sent: list[dict] = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    OpenRouterProvider("m", "k", transport=httpx.MockTransport(handler)).complete("p")
    assert sent[0]["provider"] == {"data_collection": "deny", "zdr": True}
