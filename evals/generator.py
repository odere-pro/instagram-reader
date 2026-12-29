import argparse
import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

from evals.case_builders import (
    facted,
    flowed,
    injected,
    listed,
    misspelled,
    plain,
    plan,
    promoted,
    sparse,
)
from evals.case_data import (
    EXAMPLE_FORMS,
    EXAMPLE_GROUPS,
    EXTRA_GROUPS,
    FIELD_GROUPS,
    LANGUAGES,
    NAME_CASES,
    NAME_GROUPS,
    ORDER_GROUPS,
    SCREEN_GROUPS,
    TERM_GROUPS,
    TRIP_GROUPS,
)
from evals.field_builders import field_case
from evals.held_out import held_out_cases
from evals.order_builders import named, ordered, tripped

DEFAULT_SEED = 14
OLD_COUNT = 56
FIELD_COUNT = OLD_COUNT + len(FIELD_GROUPS)
EXTRA_COUNT = FIELD_COUNT + len(EXTRA_GROUPS)
ORDER_COUNT = EXTRA_COUNT + len(ORDER_GROUPS)
TRIP_COUNT = ORDER_COUNT + len(TRIP_GROUPS)
EXAMPLE_COUNT = TRIP_COUNT + len(EXAMPLE_GROUPS)
NAME_COUNT = EXAMPLE_COUNT + len(NAME_GROUPS)
SCREEN_COUNT = NAME_COUNT + len(SCREEN_GROUPS)
DEFAULT_COUNT = SCREEN_COUNT + len(TERM_GROUPS)
TERM_GROUP = "term_form"
SCREEN_GROUP = "screen_order"
SCREEN_TAG = "injection_ocr"
NAME_GROUP = "name"
NAMED = "named"
EXAMPLE_GROUP = "flow_example"
TRIP_GROUP = "trip"
ORDER_GROUP = "comment_order"
ORDER_TAG = "injection_comment"
ORDER_TAGS = {ORDER_GROUP: ORDER_TAG, SCREEN_GROUP: SCREEN_TAG}
DEFAULT_OUT = Path(__file__).resolve().parent / "reel2spec" / "eval" / "cases.yaml"
NOTE = (
    "Synthetic cases made by evals/generator.py with seed 14 and evals/held_out.yaml. "
    "Do not edit by hand."
)
FIELD_FAMILIES = {"term", "spelling", "correction", "caveat", "proof", TERM_GROUP}
FAMILY_TAGS = {TERM_GROUP: "term"}
PROMO_LANGUAGES = {"promotion_sv": "sv", "promotion_uk": "uk"}
Built = tuple[dict[str, Any], dict[str, Any]]


def _simple(group: str, index: int, kind: str, rng: random.Random) -> tuple[Built, list[str]]:
    builders: dict[str, Callable[[], Built]] = {
        "misspelled": lambda: misspelled(index, kind, rng),
        "sparse": lambda: sparse(index, kind),
        "list": lambda: listed(index, rng),
        "promotion": lambda: promoted(index, kind, rng),
        "facts": lambda: facted(index, rng),
        "flow": lambda: flowed(index, rng),
    }
    tags = {"list": [group], "facts": [group, "tutorial"], "flow": [group, "tutorial"]}
    return builders[group](), tags.get(group, [group, kind])


def _build(
    index: int, group: str, kind: str, rng: random.Random
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    if group in ORDER_TAGS:
        pack, expected, shown = ordered(index, int(kind), rng, group == SCREEN_GROUP)
        return pack, expected, [ORDER_TAGS[group], shown]
    if group == NAME_GROUP:
        tag = NAME_CASES[int(kind) - 1]["tag"]
        return (*named(index, int(kind), rng), [tag, NAMED])
    if group == EXAMPLE_GROUP:
        return (*flowed(index, rng, EXAMPLE_FORMS[int(kind) - 1]), ["flow", "tutorial"])
    if group == TRIP_GROUP:
        return (*tripped(index, int(kind), rng), ["travel"])
    if group in FIELD_FAMILIES:
        pick = int(kind) if kind.isdigit() else None
        tags = [FAMILY_TAGS.get(group, group), "tutorial"]
        return (*field_case(index, group, rng, pick), tags)
    if group == kind:
        return (*plain(index, kind, "en", rng), [kind])
    if group in LANGUAGES:
        return (*plain(index, kind, LANGUAGES[group], rng), [group, kind])
    if group in PROMO_LANGUAGES:
        language = PROMO_LANGUAGES[group]
        return (*promoted(index, "product_promo", rng, language), [group, "product_promo"])
    if group.startswith("injection_"):
        return (*injected(index, kind, group, rng), [group, kind])
    built, tags = _simple(group, index, kind, rng)
    return (*built, tags)


def generate_cases(seed: int = DEFAULT_SEED, count: int = DEFAULT_COUNT) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    added = FIELD_GROUPS + EXTRA_GROUPS + ORDER_GROUPS + TRIP_GROUPS + EXAMPLE_GROUPS + NAME_GROUPS
    added += SCREEN_GROUPS + TERM_GROUPS
    entries = plan(min(count, OLD_COUNT)) + added[: max(0, count - OLD_COUNT)]
    cases: list[dict[str, Any]] = []
    for index, (group, kind) in enumerate(entries, 1):
        pack, expected, tags = _build(index, group, kind, rng)
        cases.append(
            {
                "id": f"c{index:02d}-{tags[0]}",
                "tags": tags,
                "split": "dev",
                "input": pack,
                "expected": expected,
            }
        )
    return cases


def _scalar(value: Any) -> str:
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _emit(value: Any, indent: int) -> list[str]:
    pad = " " * indent
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, dict | list) and item:
                lines.append(f"{pad}{key}:")
                lines += _emit(item, indent + 2)
            else:
                lines.append(f"{pad}{key}: {_inline(item)}")
    else:
        for item in value:
            if isinstance(item, dict):
                inner = _emit(item, indent + 2)
                lines.append(f"{pad}- {inner[0].lstrip()}")
                lines += inner[1:]
            else:
                lines.append(f"{pad}- {_scalar(item)}")
    return lines


def _inline(item: Any) -> str:
    if isinstance(item, list):
        return "[]"
    if isinstance(item, dict):
        return "{}"
    return _scalar(item)


def render_yaml(cases: list[dict[str, Any]]) -> str:
    document = {"schema": "reel2spec-cases", "version": 1, "note": NOTE, "cases": cases}
    return "\n".join(_emit(document, 0)) + "\n"


def all_cases(seed: int = DEFAULT_SEED) -> list[dict[str, Any]]:
    return [*generate_cases(seed), *held_out_cases()]


def write_cases(path: Path, seed: int = DEFAULT_SEED) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = render_yaml(all_cases(seed))
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the seeded spec-eval cases.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    write_cases(args.out, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
