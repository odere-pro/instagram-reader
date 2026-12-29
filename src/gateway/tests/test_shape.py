import json

import pytest

from gateway.shape import fits

pytestmark = pytest.mark.req("RS-08")

SCHEMA = {
    "$defs": {
        "Kind": {"enum": ["x", "y"], "type": "string"},
        "Item": {
            "type": "object",
            "properties": {"kind": {"$ref": "#/$defs/Kind"}, "size": {"type": "integer"}},
            "required": ["kind"],
            "additionalProperties": False,
        },
    },
    "type": "object",
    "properties": {
        "items": {"type": "array", "items": {"$ref": "#/$defs/Item"}},
        "flag": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
        "free": {},
    },
    "required": ["items"],
}


@pytest.mark.parametrize(
    "answer",
    [
        {"items": []},
        {"items": [{"kind": "x"}, {"kind": "y", "size": 3}]},
        {"items": [{"kind": "x", "size": "3"}], "flag": None},
        {"items": [], "flag": True, "free": {"any": 1}, "more": 1},
    ],
)
def test_an_answer_that_follows_the_schema_fits(answer: object) -> None:
    assert fits(json.dumps(answer), SCHEMA) is True


@pytest.mark.parametrize(
    "answer",
    [
        None,
        [],
        {},
        {"items": {}},
        {"items": ["x"]},
        {"items": [{"kind": "z"}]},
        {"items": [{"size": 1}]},
        {"items": [{"kind": "x", "other": 1}]},
        {"items": [{"kind": "x", "size": None}]},
        {"items": [], "flag": []},
    ],
)
def test_an_answer_that_breaks_the_schema_does_not_fit(answer: object) -> None:
    assert fits(json.dumps(answer), SCHEMA) is False


@pytest.mark.parametrize("text", ["", "words", '{"items": [', '```json\n{"items": []}\n```'])
def test_a_text_that_is_no_json_does_not_fit(text: str) -> None:
    assert fits(text, SCHEMA) is False


def test_a_text_that_is_nested_too_deep_does_not_fit() -> None:
    assert fits("[" * 200_000, SCHEMA) is False


def test_the_real_spec_schema_takes_a_real_spec() -> None:
    from cli.fakes import SPEC
    from kernel.models import Spec

    schema = Spec.model_json_schema()
    assert fits(SPEC.model_dump_json(), schema) is True
    assert fits(json.dumps({**SPEC.model_dump(), "content_type": "odd"}), schema) is False
