import re
from collections import Counter

from kernel.models import Arrow, Box, Drawing, TierItem
from visuals.check import WORDS, key, names_in, plain

GRAM = 5
SAME_PAGE = 0.6
NOTHING_NEW = 0.8
TOLD_SHARE = 0.9
THIN_SHARE = 0.5
MIN_CUT = 3
CUT_SHARE = 0.7
PART_SHARE = 0.5
SHARED_ROWS = 2
DIGITS = re.compile(r"\d+")
NEGATIONS = ("in", "un", "non", "dis", "im", "ir", "il")
CHANGED_SHARE = 0.5
Part = tuple[str, ...]


def _negates(short: str, whole: str) -> bool:
    return any(whole == f"{start}{short}" for start in NEGATIONS)


def _hides_letters(first: str, second: str) -> bool:
    short, whole = sorted((first, second), key=len)
    if len(short) < MIN_CUT or DIGITS.findall(short) != DIGITS.findall(whole):
        return False
    if _negates(short, whole):
        return False
    letters = iter(whole)
    in_order = all(letter in letters for letter in short)
    return in_order and (whole.startswith(short) or len(short) >= CUT_SHARE * len(whole))


def _same(first: str, second: str) -> bool:
    short, whole = sorted((first, second), key=len)
    equal_numbers = DIGITS.findall(short) == DIGITS.findall(whole)
    if short == whole:
        return bool(short)
    return len(short) >= MIN_CUT and equal_numbers and whole.endswith(short) and not _negates(
        short, whole
    )


def _alike(first: str, second: str) -> bool:
    return _same(first, second) or _hides_letters(first, second)


def _parts(drawing: Drawing) -> list[Part]:
    return [
        *(("tier", t.tier, key(t.item)) for t in drawing.tiers),
        *(("box", key(box.name)) for box in drawing.boxes),
        *(("arrow", key(a.start), key(a.end)) for a in drawing.arrows),
        *(("row", *map(key, row)) for row in drawing.rows),
    ]


def _labels(drawing: Drawing) -> list[Part]:
    texts = [text for box in drawing.boxes for text in (box.group, box.detail, *box.items)]
    return [("box", key(text)) for text in (drawing.title, *texts) if drawing.boxes and key(text)]


def _has_part(part: Part, others: list[Part]) -> bool:
    alike = _same if part[0] == "tier" else _alike
    asked = [(place, text) for place, text in enumerate(part) if place and text]
    return any(
        part[0] == other[0]
        and len(part) <= len(other)
        and all(alike(text, other[place]) for place, text in asked)
        for other in others
    )


def holds(later: Drawing, first: Drawing, share: float = 1) -> bool:
    parts, others = _parts(first), [*_parts(later), *_labels(later)]
    held = sum(_has_part(part, others) for part in parts)
    return bool(parts) and later.kind == first.kind and held >= share * len(parts)


def _ranks(whole: Drawing, row: TierItem) -> bool:
    name = key(row.item)
    items = [key(other.item) for other in whole.tiers if other.tier == row.tier]
    return any(_same(name, item) for item in items) or (
        len(name) > MIN_CUT and any(item.startswith(name) for item in items)
    )


def part_of(whole: Drawing, part: Drawing) -> bool:
    ranked = whole.kind == part.kind == "tier_list" and len(whole.tiers) > len(part.tiers)
    if not ranked or not part.tiers:
        return False
    return sum(_ranks(whole, row) for row in part.tiers) >= PART_SHARE * len(part.tiers)


def _same_row(row: list[str], other: list[str]) -> bool:
    (name, *cells), (known, *others) = map(key, row), map(key, other)
    if not name or not known:
        return False
    pairs = zip(cells, others, strict=False)
    agree = all(_alike(cell, one) for cell, one in pairs if cell and one)
    return name == known or (_alike(name, known) and agree)


def _repeated_names(*tables: Drawing) -> set[str]:
    counts = [Counter(key(row[0]) for row in table.rows) for table in tables]
    return {name for count in counts for name, times in count.items() if times > 1}


def _match(row: list[str], table: Drawing, repeated: set[str]) -> list[str] | None:
    equal = [one for one in table.rows if [*map(key, one)] == [*map(key, row)]]
    if equal or key(row[0]) in repeated:
        alike = (one for one in table.rows if len(one) == len(row) and _all_alike(row, one))
        return equal[0] if equal else next(alike, None)
    return next((one for one in table.rows if _same_row(one, row)), None)


def _all_alike(row: list[str], other: list[str]) -> bool:
    return all(_alike(key(cell), key(one)) for cell, one in zip(row, other, strict=True))


def _new_rows(first: Drawing, later: Drawing) -> list[list[str]]:
    repeated = _repeated_names(first, later)
    return [row for row in later.rows if _match(row, first, repeated) is None]


def _shared_rows(first: Drawing, later: Drawing) -> list[tuple[list[str], list[str]]]:
    repeated = _repeated_names(first, later)
    pairs = [(one, _match(one, later, repeated)) for one in first.rows]
    return [(one, same) for one, same in pairs if same is not None]


def _same_heads(first: Drawing, later: Drawing) -> bool:
    heads, others = [*map(key, first.columns)], [*map(key, later.columns)]
    if not any(heads) or not any(others):
        return bool(key(first.title))
    pairs = zip(heads, others, strict=False)
    return all(_alike(head, one) for head, one in pairs if head and one)


def _one_page(first: Drawing, later: Drawing) -> bool:
    tables = first.kind == later.kind == "table" and first.rows and later.rows
    if not tables or key(first.title) != key(later.title) or not _same_heads(first, later):
        return False
    same_width = len(first.rows[0]) == len(later.rows[0])
    return same_width and len(_shared_rows(first, later)) >= SHARED_ROWS


def _changed(row: list[str], later: list[str]) -> bool:
    pairs = zip(map(key, row[1:]), map(key, later[1:]), strict=False)
    return any(cell and new and not _alike(cell, new) for cell, new in pairs)


def replaces(later: Drawing, first: Drawing) -> bool:
    if not _one_page(first, later):
        return False
    shared = _shared_rows(first, later)
    is_whole = len(shared) == len(first.rows) or bool(_new_rows(first, later))
    return is_whole and sum(_changed(*pair) for pair in shared) > CHANGED_SHARE * len(shared)


def continues(first: Drawing, later: Drawing) -> bool:
    if not _one_page(first, later) or replaces(later, first):
        return False
    scrolls = bool(_new_rows(first, later) and _new_rows(later, first))
    return scrolls or any(_changed(*pair) for pair in _shared_rows(first, later))


def _last_cell(cell: str, later: str) -> str:
    is_cut = len(key(later)) < len(key(cell)) and _hides_letters(key(later), key(cell))
    return cell if not key(later) or is_cut else later


def _last_row(row: list[str], later: Drawing, repeated: set[str]) -> list[str]:
    same = _match(row, later, repeated) or row
    return [_last_cell(cell, new) for cell, new in zip(row, same, strict=False)]


def joined(first: Drawing, later: Drawing) -> Drawing:
    columns = first.columns if any(first.columns) else later.columns
    repeated = _repeated_names(first, later)
    known = [_last_row(row, later, repeated) for row in first.rows]
    return first.model_copy(
        update={"rows": [*known, *_new_rows(first, later)], "columns": columns}
    )


def _words(texts: list[str]) -> set[str]:
    words = {word for text in texts for word in WORDS.findall(text.lower())}
    return {word for word in words if len(word) >= MIN_CUT or DIGITS.search(word)}


def _texts(drawing: Drawing) -> list[str]:
    details = [text for box in drawing.boxes for text in (box.detail, *box.items)]
    return [*names_in(drawing), *details]


def is_thin(drawing: Drawing, first: Drawing) -> bool:
    drawn, wanted = (len(plain(" ".join(_texts(made)))) for made in (drawing, first))
    return drawn < THIN_SHARE * wanted


def _all_words(drawing: Drawing) -> set[str]:
    groups = [box.group for box in drawing.boxes]
    return _words([drawing.title, *groups, *_texts(drawing)])


def _knows(known: set[str], words: set[str]) -> bool:
    told = sum(
        word in known or any(_hides_letters(word, one) for one in known) for word in words
    )
    return bool(words) and told >= TOLD_SHARE * len(words)


def _told(other: Drawing, drawing: Drawing) -> bool:
    return _knows(_all_words(other), _words(_texts(drawing)))


def repeats(later: Drawing, first: Drawing) -> bool:
    return holds(later, first) and _knows(_all_words(later), _words(names_in(first)))


def _whole_tier(row: TierItem, others: list[TierItem]) -> TierItem:
    same = [o for o in others if (o.tier, key(o.item)) == (row.tier, key(row.item))]
    reason = row.reason or next((o.reason for o in same if o.reason), "")
    return row.model_copy(update={"reason": reason})


def _whole_arrow(arrow: Arrow, others: list[Arrow]) -> Arrow:
    ends = key(arrow.start), key(arrow.end)
    same = [o.label for o in others if (key(o.start), key(o.end)) == ends and o.label]
    return arrow.model_copy(update={"label": arrow.label or next(iter(same), "")})


def _whole_box(box: Box, others: list[Box], known: set[str]) -> Box:
    if box.detail or box.items:
        return box
    same = [o for o in others if key(o.name) == key(box.name)]
    new = [o for o in same if not _words([o.detail, *o.items]) <= known]
    return box.model_copy(update={"detail": new[0].detail, "items": new[0].items}) if new else box


def with_lost_texts(drawing: Drawing, dropped: Drawing) -> Drawing:
    known = _all_words(drawing)
    return drawing.model_copy(
        update={
            "tiers": [_whole_tier(row, dropped.tiers) for row in drawing.tiers],
            "arrows": [_whole_arrow(arrow, dropped.arrows) for arrow in drawing.arrows],
            "boxes": [_whole_box(box, dropped.boxes, known) for box in drawing.boxes],
        }
    )


def _cut_words(drawing: Drawing, other: Drawing) -> int:
    words, known = _words(_texts(drawing)), _all_words(other)
    return sum(
        word not in known and any(len(one) > len(word) and _hides_letters(word, one)
                                  for one in known)
        for word in words
    )


def better(first: Drawing, second: Drawing) -> bool:
    return _cut_words(first, second) < _cut_words(second, first)


def tells(other: Drawing, drawing: Drawing) -> bool:
    if other.kind == drawing.kind:
        return holds(other, drawing) and _told(other, drawing)
    if "tier_list" in (other.kind, drawing.kind) or drawing.arrows:
        return False
    return _told(other, drawing)


def _grams(text: str) -> set[str]:
    lines = [plain(line) for line in re.split(r"[\n|]", text)]
    return {line[at : at + GRAM] for line in lines for at in range(len(line) - GRAM + 1)}


def _covered(text: str, other: str) -> float:
    grams = _grams(text)
    return len(grams & _grams(other)) / len(grams) if grams else 0.0


def nothing_new(text: str, earlier: str) -> bool:
    return _covered(text, earlier) >= NOTHING_NEW


def on_page(text: str, other: str) -> bool:
    return _covered(text, other) >= SAME_PAGE


def same_page(text: str, other: str) -> bool:
    return on_page(text, other) or on_page(other, text)


def fuller(text: str, other: str) -> bool:
    return len(_grams(text)) > len(_grams(other))
