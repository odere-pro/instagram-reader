from collections.abc import Sequence
from itertools import pairwise

from kernel.models import Arrow, Box, Drawing, Link, Visual
from render.tables import NOT_STATED, bold, cell, stated, table

IMAGE_WIDTH = 360
MARKS = {"box": ("[", "]"), "oval": ("([", "])"), "diamond": ("{", "}")}
DIRECTIONS = {"down": "TD", "right": "LR"}
PERCENTS = "#37;#37;"
LABEL_MARKS = str.maketrans({'"': "'", "`": "'", "<": "#lt;", ">": "#gt;"})


def _label(text: str) -> str:
    return " ".join(text.translate(LABEL_MARKS).replace("%%", PERCENTS).split())


def _key(name: str) -> str:
    return " ".join(name.lower().split())


def _box_text(box: Box) -> str:
    name = f"{_label(box.number)} · {_label(box.name)}" if box.number.strip() else _label(box.name)
    items = " · ".join(_label(item) for item in box.items)
    return "<br/>".join(part for part in (name, _label(box.detail), items) if part)


def _node(key: str, box: Box) -> str:
    left, right = MARKS[box.shape]
    return f'{key}{left}"{_box_text(box)}"{right}'


def _nodes(boxes: Sequence[Box], ids: dict[str, str]) -> list[str]:
    lines: list[str] = []
    drawn: list[str] = []
    for box in boxes:
        group = box.group
        if not group:
            lines.append(f"    {_node(ids[_key(box.name)], box)}")
        elif group not in drawn:
            drawn.append(group)
            lines.append(f'    subgraph g{len(drawn)}["{_label(group)}"]')
            lines += [
                f"        {_node(ids[_key(inner.name)], inner)}"
                for inner in boxes
                if inner.group == group
            ]
            lines.append("    end")
    return lines


def _edges(arrows: Sequence[Arrow], ids: dict[str, str]) -> list[str]:
    plain_line = "-.->" if any(arrow.label.strip() for arrow in arrows) else "-->"
    edges: list[str] = []
    for arrow in arrows:
        words = _label(arrow.label)
        line = f'-->|"{words}"|' if words else plain_line
        edges.append(f"    {ids[_key(arrow.start)]} {line} {ids[_key(arrow.end)]}")
    return edges


def mermaid(boxes: Sequence[Box], arrows: Sequence[Arrow], direction: str = "down") -> str:
    ids = {_key(box.name): f"n{number}" for number, box in enumerate(boxes, 1)}
    head = f"flowchart {DIRECTIONS[direction]}"
    lines = ["```mermaid", head, *_nodes(boxes, ids), *_edges(arrows, ids), "```"]
    return "\n".join(lines)


def flow_diagram(stages: Sequence[str], links: Sequence[Link]) -> str:
    boxes: dict[str, Box] = {}
    for name in [*stages, *(name for link in links for name in (link.start, link.end))]:
        boxes.setdefault(_key(name), Box(name=name))
    arrows = [Arrow(start=link.start, end=link.end, label=link.label) for link in links]
    if not arrows:
        arrows = [
            Arrow(start=first.name, end=second.name)
            for first, second in pairwise(boxes.values())
        ]
    return mermaid(list(boxes.values()), arrows)


def _tier(tier: str) -> str:
    return bold(tier) if tier.strip() else NOT_STATED


def _redrawn(drawing: Drawing) -> str:
    if drawing.kind == "picture":
        return ""
    if drawing.kind == "diagram":
        return mermaid(drawing.boxes, drawing.arrows, drawing.direction)
    if drawing.kind == "tier_list":
        rows = [[_tier(t.tier), cell(t.item), stated(t.reason)] for t in drawing.tiers]
        return table(["Tier", "Item", "Reason"], rows)
    return table(
        [cell(column) for column in drawing.columns],
        [[cell(text) for text in row] for row in drawing.rows],
    )


def _figure(visual: Visual) -> str:
    drawing = visual.drawing
    title = cell(drawing.title) if drawing and drawing.title.strip() else f"Frame {visual.frame}"
    alt = title.replace('"', "'")
    blocks = [
        f"### {title}",
        f'<img src="{visual.image}" alt="{alt}" width="{IMAGE_WIDTH}">',
        f"*Frame {visual.frame} of the Reel*",
        _redrawn(drawing) if drawing else "",
    ]
    return "\n\n".join(block for block in blocks if block)


def figures(visuals: Sequence[Visual]) -> str:
    return "\n\n".join(_figure(visual) for visual in visuals) or "- none"


def has_diagram(visuals: Sequence[Visual]) -> bool:
    return any(visual.drawing and visual.drawing.kind == "diagram" for visual in visuals)
