import re

from kernel.models import Drawing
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
Part = tuple[str, ...]


def _hides_letters(first: str, second: str) -> bool:
    short, whole = sorted((first, second), key=len)
    if len(short) < MIN_CUT or DIGITS.findall(short) != DIGITS.findall(whole):
        return False
    letters = iter(whole)
    in_order = all(letter in letters for letter in short)
    return in_order and (whole.startswith(short) or len(short) >= CUT_SHARE * len(whole))


def _same(first: str, second: str) -> bool:
    short, whole = sorted((first, second), key=len)
    equal_numbers = DIGITS.findall(short) == DIGITS.findall(whole)
    return bool(short) and equal_numbers and whole.endswith(short)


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


def part_of(whole: Drawing, part: Drawing) -> bool:
    ranked = whole.kind == part.kind == "tier_list"
    return ranked and len(whole.tiers) > len(part.tiers) and holds(whole, part, PART_SHARE)


def _new_rows(first: Drawing, later: Drawing) -> list[list[str]]:
    names = [key(row[0]) for row in first.rows if key(row[0])]
    return [
        row
        for row in later.rows
        if not (key(row[0]) and any(_alike(key(row[0]), name) for name in names))
    ]


def continues(first: Drawing, later: Drawing) -> bool:
    tables = first.kind == later.kind == "table" and first.rows and later.rows
    if not tables or key(first.title) != key(later.title):
        return False
    new = _new_rows(first, later)
    same_width = len(first.rows[0]) == len(later.rows[0])
    shared = len(later.rows) - len(new)
    return same_width and bool(new) and shared >= SHARED_ROWS and bool(_new_rows(later, first))


def joined(first: Drawing, later: Drawing) -> Drawing:
    columns = first.columns if any(first.columns) else later.columns
    rows = [*first.rows, *_new_rows(first, later)]
    return first.model_copy(update={"rows": rows, "columns": columns})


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
