from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from kernel.models import (
    Claim,
    CommentNote,
    DataItem,
    Entity,
    Evidence,
    Example,
    Fact,
    FlowStep,
    Insight,
    Link,
    NextAction,
    OcrLine,
    ReelInfo,
    Segment,
    Spec,
    Step,
    Term,
    Transcript,
)

pytestmark = pytest.mark.req("RS-10")

ENTITY = {
    "type": "product",
    "name": "X",
    "variants": [],
    "source_tag": "[CAPTION]",
    "confidence": "high",
}
CLAIM = {
    "claim": "c",
    "metric": "m",
    "baseline": "b",
    "pass_threshold": "",
    "source_tag": "[ASR 00:01]",
    "how_to_verify": "look",
}
ACTION = {"kind": "build", "action": "a", "pass_test": "p"}
DATA_ITEM = {"what": "w", "why": "y", "where_to_get": "z", "priority": "P1"}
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
    "blocker": "",
    "facts": [],
    "insights": [],
    "language": "en",
    "content_type": "tutorial",
    "ad_disclosed": None,
    "entities": [ENTITY],
    "claims": [CLAIM],
    "research_questions": ["q"],
    "data_to_collect": [DATA_ITEM],
    "ambiguities": [],
    "next_actions": [ACTION],
}
REEL = {
    "id": "i",
    "url": "u",
    "caption": "c",
    "hashtags": ["#a"],
    "author_name": "n",
    "author_handle": "h",
    "upload_date": "20240101",
    "duration_s": 3.5,
    "comments": ["x"],
}
SEGMENT = {"start_s": 0.0, "end_s": 1.0, "text": "t"}

CASES: list[tuple[type[BaseModel], dict[str, Any], tuple[str, Any]]] = [
    (ReelInfo, REEL, ("duration_s", "long")),
    (Segment, SEGMENT, ("start_s", "soon")),
    (Transcript, {"language": "en", "segments": [SEGMENT]}, ("segments", "x")),
    (OcrLine, {"frame": 1, "text": "t", "score": 0.9}, ("frame", "one")),
    (Evidence, {"text": "t", "tags": ["[CAPTION]"]}, ("tags", "x")),
    (Entity, ENTITY, ("type", "robot")),
    (Claim, CLAIM, ("claim", ["x"])),
    (DataItem, DATA_ITEM, ("priority", "P9")),
    (
        Insight,
        {"kind": "steps", "point": "p", "details": ["d"], "source_tag": "[CAPTION]"},
        ("kind", "poem"),
    ),
    (FlowStep, {"name": "n", "role": "r", "source_tag": "[CAPTION]"}, ("name", ["x"])),
    (
        Link,
        {"start": "a", "end": "b", "label": "l", "source_tag": "[CAPTION]"},
        ("end", ["x"]),
    ),
    (
        Example,
        {"input": "i", "decision": "d", "result": "r", "source_tag": "[CAPTION]"},
        ("result", 3),
    ),
    (
        Term,
        {"status": "not_defined", "term": "t", "definition": "", "source_tag": "[CAPTION]"},
        ("status", "maybe"),
    ),
    (Step, {"action": "a", "source_tag": "[CAPTION]"}, ("action", ["x"])),
    (
        CommentNote,
        {"kind": "question", "text": "t", "source_tag": "[COMMENT 1]"},
        ("kind", "joke"),
    ),
    (NextAction, ACTION, ("kind", "wait")),
    (
        Fact,
        {"kind": "number", "name": "n", "value": "8", "unit": "GB", "source_tag": "[OCR f1]"},
        ("kind", "poem"),
    ),
    (Spec, SPEC, ("content_type", "poem")),
]


@pytest.mark.parametrize(("model", "sample", "bad"), CASES)
def test_valid_sample(model: type[BaseModel], sample: dict[str, Any], bad: tuple[str, Any]) -> None:
    assert model.model_validate(sample)


@pytest.mark.parametrize(("model", "sample", "bad"), CASES)
def test_bad_value(model: type[BaseModel], sample: dict[str, Any], bad: tuple[str, Any]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**sample, bad[0]: bad[1]})


@pytest.mark.parametrize(("model", "sample", "bad"), CASES)
def test_extra_key(model: type[BaseModel], sample: dict[str, Any], bad: tuple[str, Any]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**sample, "extra": 1})


@pytest.mark.parametrize(("model", "sample", "bad"), CASES)
def test_missing_field(
    model: type[BaseModel], sample: dict[str, Any], bad: tuple[str, Any]
) -> None:
    for key in sample:
        with pytest.raises(ValidationError):
            model.model_validate({k: v for k, v in sample.items() if k != key})


def test_schema_required_and_closed() -> None:
    schema = Spec.model_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(SPEC)
    for definition in schema["$defs"].values():
        assert definition["additionalProperties"] is False
        assert set(definition["required"]) == set(definition["properties"])


def test_a_closed_list_field_comes_first_in_each_item() -> None:
    assert list(Insight.model_fields) == ["kind", "point", "details", "source_tag"]
    assert list(Fact.model_fields) == ["kind", "name", "value", "unit", "source_tag"]
    assert list(Term.model_fields) == ["status", "term", "definition", "source_tag"]
    assert list(CommentNote.model_fields) == ["kind", "text", "source_tag"]
    assert list(NextAction.model_fields) == ["kind", "action", "pass_test"]
    assert next(iter(Entity.model_fields)) == "type"


def test_the_new_closed_values_validate() -> None:
    assert Spec.model_validate({**SPEC, "content_type": "explainer"})
    for kind in ("concept", "protocol", "category"):
        assert Entity.model_validate({**ENTITY, "type": kind})
    assert Insight.model_validate(
        {"kind": "analogy", "point": "p", "details": [], "source_tag": "[CAPTION]"}
    )


def test_the_spec_holds_no_topic_no_intent_and_no_key_idea() -> None:
    for name in ("main_topic", "intent", "key_idea"):
        assert name not in Spec.model_fields
