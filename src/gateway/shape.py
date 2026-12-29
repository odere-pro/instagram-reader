import json
from typing import Any

KINDS: dict[str, type | tuple[type, ...]] = {
    "object": dict,
    "array": list,
    "string": str,
    "null": type(None),
    "integer": (int, float, str),
    "number": (int, float, str),
    "boolean": (bool, int, float, str),
}


CONTEXT_WORDS = ("exceeds", "context")


class CutAnswer(RuntimeError):
    def __init__(self, limit: int) -> None:
        super().__init__(f"The local model cut its answer at the limit of {limit} tokens")


class FullContext(RuntimeError):
    def __init__(self, size: int) -> None:
        super().__init__(
            f"The prompt and the answer do not fit in the context of {size} tokens"
        )


def says_too_long(error: Exception) -> bool:
    text = str(error).lower()
    return all(word in text for word in CONTEXT_WORDS)


def object_matches(value: dict, schema: dict, root: dict) -> bool:
    fields = schema.get("properties", {})
    if not set(schema.get("required", [])) <= set(value):
        return False
    if schema.get("additionalProperties") is False and not set(value) <= set(fields):
        return False
    return all(matches(value[name], fields[name], root) for name in fields if name in value)


def matches(value: Any, schema: dict, root: dict) -> bool:
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        return matches(value, root["$defs"][name], root)
    if "anyOf" in schema:
        return any(matches(value, option, root) for option in schema["anyOf"])
    if not isinstance(value, KINDS.get(schema.get("type", ""), object)):
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if isinstance(value, dict):
        return object_matches(value, schema, root)
    if isinstance(value, list):
        return all(matches(item, schema.get("items", {}), root) for item in value)
    return True


def fits(text: str, schema: dict) -> bool:
    try:
        return matches(json.loads(text), schema, schema)
    except (ValueError, RecursionError):
        return False
