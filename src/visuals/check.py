import re
from difflib import SequenceMatcher

from kernel.models import Arrow, Box, Drawing, Evidence, Insight, TierItem
from kernel.tiers import TIER_NAME, are_options
from spec.number_words import speech_in_digits
from visuals.groups import aligned

TIER_ORDER = "SABCDEF"
MIN_BOXES = 2
MIN_ROWS = 2
MIN_RANKS = 2
MAX_COLUMNS = 8
COPY_SHARE = 0.5
HEARD_SHARE = 0.4
SURE_SHARE = 0.7
FILLED_SHARE = 0.4
NUMBERED_SHARE = 0.5
PICTURES = frozenset({"icon", "icons", "logo", "logos"})
NOTHING = frozenset({"none", "na", "null", "empty"})
REASON_SHARE = 0.6
FRAME_SHARE = 0.5
WORDS = re.compile(r"\w+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
NUMBER_ONLY = re.compile(r"\W*\d[\d.,\s]*\W*(?:[^\W\d_]+\W*)?")
LINE_TAG = re.compile(r"^\[[^\]]*\]", re.MULTILINE)
THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
TIER = re.compile(rf"^{TIER_NAME}$")
RANK = re.compile(rf"^\s*{TIER_NAME}\s*:\s*(.*)$", re.IGNORECASE)
ITEM_ENDS = re.compile(r"[,;|·•]|\band\b", re.IGNORECASE)
ITEM_WORD = re.compile(r"\d+(?:\.\d+)*|[^\W\d_]+[+#]*")
MARKS = {**dict.fromkeys("✓✔✅☑", "yes"), **dict.fromkeys("✗✘✕✖❌☒", "no")}
MARK_WORDS = frozenset(MARKS.values())
MARK_STYLE = "\ufe0f"
SIGNS = "+ -"
NAME = re.compile(r"[\w+#]+|(?<=\d)\.(?=\d)")

Item = tuple[str, list[str]]
Checked = tuple[Drawing | None, list[str]]


def _said(text: str) -> str:
    return MARKS.get(text.replace(MARK_STYLE, "").strip(), text).lower()


def plain(text: str) -> str:
    return "".join(WORDS.findall(_said(text)))


def key(text: str) -> str:
    return "".join(NAME.findall(_said(text)))


def _tidy(text: str) -> str:
    return "" if plain(text) in NOTHING else " ".join(text.split())


def _source(evidence: Evidence) -> str:
    return LINE_TAG.sub("", evidence.text)


def _share(text: str, source: str) -> float:
    words = WORDS.findall(text.lower())
    return sum(word in source for word in words) / len(words) if words else 1.0


def _held_share(text: str, evidence: Evidence) -> float:
    return _share(text, plain(_source(evidence)))


def names_in(drawing: Drawing) -> list[str]:
    names = [t.item for t in drawing.tiers] + [box.name for box in drawing.boxes]
    return names + [cell for row in drawing.rows for cell in row]


def shows(drawing: Drawing, frame_text: str) -> bool:
    names = names_in(drawing)
    written = [name for name in names if plain(name) not in MARK_WORDS]
    if names and not written:
        return False
    return _share(" ".join(written), plain(frame_text)) >= FRAME_SHARE


def _numbers(text: str) -> set[str]:
    return {number.replace(",", ".") for number in NUMBER.findall(THOUSANDS.sub("", text))}


def _known_numbers(text: str, evidence: Evidence) -> bool:
    return _numbers(text) <= _numbers(f"{_source(evidence)}\n{speech_in_digits(evidence)}")


def _unknown_names(names: list[str], title: str, evidence: Evidence) -> list[str]:
    return [
        f"The evidence does not hold the name '{name}' of the infographic '{title}'"
        for name in names
        if _held_share(name, evidence) < 1 or not _known_numbers(name, evidence)
    ]


def _tier(text: str) -> str:
    tier = _tidy(text).upper()
    match = TIER.match(tier)
    return "".join(match.groups()) if match else tier


def _rank(tier: str) -> tuple[int, int]:
    match = TIER.match(tier)
    if match is None:
        return len(TIER_ORDER), 0
    return TIER_ORDER.index(match[1]), SIGNS.index(match[2] or " ")


def _tier_list(drawing: Drawing, evidence: Evidence) -> Checked:
    findings: list[str] = []
    tiers: list[TierItem] = []
    seen: dict[str, str] = {}
    for row in drawing.tiers:
        tier, item, reason = _tier(row.tier), _tidy(row.item), _tidy(row.reason)
        if not key(item) or key(item).isdigit():
            continue
        if seen.setdefault(key(item), tier) != tier:
            findings.append(f"Dropped a second row of '{item}' with the tier '{tier}'")
        if key(item) in {key(t.item) for t in tiers}:
            continue
        held = _held_share(reason, evidence) >= REASON_SHARE and _known_numbers(reason, evidence)
        if not held:
            findings.append(f"Removed the reason of '{item}': the evidence does not hold it")
        tiers.append(TierItem(tier=tier, item=item, reason=reason if held else ""))
    if not tiers:
        return None, []
    tiers.sort(key=lambda t: _rank(t.tier))
    findings += _unknown_names([t.item for t in tiers], drawing.title, evidence)
    return drawing.model_copy(update={"tiers": tiers}), findings


def _padded(cells: list[str], width: int) -> list[str]:
    return [*cells, *[""] * (width - len(cells))][:width]


def _header(columns: list[str], rows: list[list[str]]) -> list[str]:
    texts = {plain(cell) for row in rows for cell in row}
    return [] if all(plain(column) in texts for column in columns) else columns


def _used_columns(columns: list[str], rows: list[list[str]]) -> list[int]:
    used: list[int] = []
    seen: list[tuple[str, list[str]]] = []
    for place, column in enumerate(columns):
        cells = [row[place] for row in rows]
        copies = [name for name, others in seen if others == cells and len(cells) > 1]
        repeated = any(name == column or not column for name in copies)
        if key(column) not in PICTURES and any(cells) and not repeated:
            used.append(place)
            seen.append((column, cells))
    return used


def _table(drawing: Drawing, evidence: Evidence) -> Checked:
    rows = [[_tidy(cell) for cell in row] for row in drawing.rows]
    rows = [row for row in rows if any(plain(cell) for cell in row)]
    if not rows:
        return None, []
    columns = [_tidy(column) for column in drawing.columns]
    if len(rows) > MIN_ROWS and any(columns) and [*map(key, columns)] == [*map(key, rows[0])]:
        rows = rows[1:]
    columns = _header(columns, rows)
    width = max(len(row) for row in [columns, *rows])
    rows = [_padded(row, width) for row in rows]
    if not any(columns):
        rows = aligned(rows)
        width = len(rows[0])
    columns = _padded(columns, width)
    used = _used_columns(columns, rows)
    if not used or len(used) > MAX_COLUMNS:
        return None, []
    empty = [
        f"Dropped the empty column '{column}' of the infographic '{drawing.title}'"
        for place, column in enumerate(columns)
        if column and key(column) not in PICTURES and not any(row[place] for row in rows)
    ]
    rows = [[row[place] for place in used] for row in rows]
    if len(rows) < MIN_ROWS:
        return Drawing(kind="picture", title=drawing.title), []
    filled = sum(bool(plain(text)) for row in rows for text in row)
    if filled < FILLED_SHARE * len(used) * len(rows):
        return None, []
    names = [text for row in rows for text in row]
    findings = [*empty, *_unknown_names(names, drawing.title, evidence)]
    columns = [columns[place] for place in used]
    return drawing.model_copy(update={"rows": rows, "columns": columns}), findings


def _clean_box(box: Box) -> Box:
    fields = {
        "name": _tidy(box.name),
        "number": _tidy(box.number),
        "detail": _tidy(box.detail),
        "items": [item for item in map(_tidy, box.items) if plain(item)],
        "group": "" if key(box.group) == key(box.name) else _tidy(box.group),
    }
    return box.model_copy(update=fields)


def _boxes(boxes: list[Box]) -> tuple[dict[str, Box], list[str]]:
    found: dict[str, Box] = {}
    findings: list[str] = []
    for box in map(_clean_box, boxes):
        if not key(box.name):
            continue
        first = found.setdefault(key(box.name), box)
        if (box.detail, box.items) not in ((first.detail, first.items), ("", [])):
            findings.append(f"Dropped a second box with the name '{box.name}'")
    for name, box in found.items():
        if key(box.group) in found:
            found[name] = box.model_copy(update={"group": ""})
    return found, findings


def _list_of_boxes(drawing: Drawing, boxes: list[Box], evidence: Evidence) -> Checked:
    rows = [[box.number, box.name, " · ".join(filter(None, [box.detail, *box.items]))]
            for box in boxes]
    update = {"kind": "table", "rows": rows, "columns": [], "boxes": [], "arrows": []}
    return _table(drawing.model_copy(update=update), evidence)


def _all_boxes(drawing: Drawing) -> list[Box]:
    known = {key(box.name) for box in drawing.boxes}
    if len(known) >= MIN_BOXES:
        return drawing.boxes
    ends = [end for arrow in drawing.arrows for end in (arrow.start, arrow.end)]
    return [*drawing.boxes, *(Box(name=end) for end in ends if key(end) not in known)]


def _diagram(drawing: Drawing, evidence: Evidence) -> Checked:
    boxes, findings = _boxes(_all_boxes(drawing))
    if len(boxes) < MIN_BOXES:
        return None, []
    arrows: list[Arrow] = []
    for arrow in drawing.arrows:
        start, end = boxes.get(key(arrow.start)), boxes.get(key(arrow.end))
        if start is None or end is None:
            findings.append(
                f"Dropped the arrow '{arrow.start}' to '{arrow.end}': "
                "the infographic has no such box"
            )
            continue
        if start is end and not _tidy(arrow.label):
            findings.append(f"Dropped the arrow of '{start.name}' to itself")
            continue
        whole = Arrow(start=start.name, end=end.name, label=_tidy(arrow.label))
        if whole not in arrows:
            arrows.append(whole)
    shown = list(boxes.values())
    if not arrows and not any(box.group for box in shown):
        table, notes = _list_of_boxes(drawing, shown, evidence)
        return table, [*findings, *notes]
    findings += _unknown_names([box.name for box in shown], drawing.title, evidence)
    return drawing.model_copy(update={"boxes": shown, "arrows": arrows}), findings


def _picture(drawing: Drawing, evidence: Evidence) -> Checked:
    return Drawing(kind="picture", title=drawing.title), []


def _values(row: list[str]) -> list[str]:
    starts_with_number = NUMBER_ONLY.fullmatch(row[0]) and any(
        plain(cell) and not NUMBER.search(cell) for cell in row[1:]
    )
    return row if starts_with_number else row[1:]


def _chart(drawing: Drawing, evidence: Evidence) -> Checked:
    header = {key(column) for column in drawing.columns}
    points = [row for row in drawing.rows if any(map(plain, row))]
    values = [[cell for cell in _values(row) if key(cell) not in header] for row in points]
    numbered = [row for row in values if NUMBER.search(" ".join(row))]
    if not numbered or len(numbered) < NUMBERED_SHARE * len(points):
        return _picture(drawing, evidence)
    return _table(drawing, evidence)


CHECKS = {
    "picture": _picture,
    "tier_list": _tier_list,
    "table": _table,
    "chart": _chart,
    "diagram": _diagram,
}


def checked(drawing: Drawing, evidence: Evidence) -> Checked:
    check = CHECKS.get(drawing.kind)
    if check is None:
        return None, []
    return check(drawing.model_copy(update={"title": _tidy(drawing.title)}), evidence)


def _likeness(word: str, other: str) -> float:
    if word[0].isdigit() or other[0].isdigit():
        return float(word == other)
    return SequenceMatcher(None, word, other).ratio()


def _within(words: list[str], others: list[str]) -> bool:
    best = [max((_likeness(word, one) for one in others), default=0.0) for word in words]
    return bool(best) and min(best) >= HEARD_SHARE and max(best) >= SURE_SHARE


def _shares_item(text: str, items: list[Item], tier: str) -> bool:
    names = [ITEM_WORD.findall(name) for name in ITEM_ENDS.split(text.lower())]
    return any(
        _within(name, item) or _within(item, name)
        for name in names
        for ranked, item in items
        if tier in ("", ranked)
    )


def _repeats_ranking(insight: Insight, items: list[Item]) -> bool:
    ranks = [RANK.match(detail) for detail in insight.details]
    rows = [(f"{rank[1]}{rank[2]}".upper(), rank[3]) for rank in ranks if rank]
    if len(rows) < MIN_RANKS or len(rows) < len(ranks):
        return False
    options = are_options(insight.point, insight.details)
    filled = [row for row in rows if plain(row[1]) and plain(row[1]) not in NOTHING]
    shared = sum(_shares_item(text, items, tier if options else "") for tier, text in filled)
    return shared >= COPY_SHARE * len(filled)


def without_rankings(
    insights: list[Insight], drawings: list[Drawing]
) -> tuple[list[Insight], list[str]]:
    ranked = [row for made in drawings for row in made.tiers]
    items = [(_tier(row.tier), ITEM_WORD.findall(row.item.lower())) for row in ranked]
    kept: list[Insight] = []
    findings: list[str] = []
    for insight in insights:
        if items and _repeats_ranking(insight, items):
            findings.append(
                f"Dropped the insight '{insight.point}': the tier table shows this ranking"
            )
        else:
            kept.append(insight)
    return kept, findings


def is_blank(drawing: Drawing) -> bool:
    names = names_in(drawing)
    empty = bool(names) and not any(map(plain, names)) and drawing.kind != "chart"
    return drawing.kind == "none" or empty
