import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_SPECS = Path("specs")
SCHEMA_FILE = "schema.json"
UNKNOWN_NAME = "The evidence does not hold the name"
Visual = dict[str, Any]


def _kind(visual: Visual) -> str:
    return (visual.get("drawing") or {}).get("kind", "")


def to_check(spec: dict[str, Any]) -> list[str]:
    visuals: list[Visual] = spec.get("visuals") or []
    empty = [
        f"frame {visual['frame']}: no drawing, the screenshot only"
        for visual in visuals
        if not visual.get("drawing")
    ]
    ranked = [visual["frame"] for visual in visuals if _kind(visual) == "tier_list"]
    rankings = [f"frame {frame}: one of {len(ranked)} rankings" for frame in ranked]
    unknown = [note for note in spec.get("findings") or [] if note.startswith(UNKNOWN_NAME)]
    return [*empty, *(rankings if len(ranked) > 1 else []), *unknown]


def _row(name: str, spec: dict[str, Any], notes: list[str]) -> str:
    kinds = [_kind(visual) for visual in spec.get("visuals") or []]
    pictures = kinds.count("picture")
    drawings = sum(bool(kind) for kind in kinds) - pictures
    return f"{name}: {drawings} drawings, {pictures} pictures, {len(notes)} to check"


def audit(folder: Path) -> list[str]:
    rows: list[str] = []
    counts: list[int] = []
    for path in sorted(folder.glob("*.json")):
        if path.name == SCHEMA_FILE:
            continue
        spec = json.loads(path.read_text())
        notes = to_check(spec)
        counts.append(len(notes))
        rows += [_row(path.stem, spec, notes), *(f"  {note}" for note in notes)]
    doubtful = sum(bool(count) for count in counts)
    head = f"{len(counts)} specs, {sum(counts)} frames to check by eye in {doubtful} specs"
    return [head, *rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spec_audit")
    parser.add_argument("--specs", type=Path, default=DEFAULT_SPECS)
    print("\n".join(audit(parser.parse_args(argv).specs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
