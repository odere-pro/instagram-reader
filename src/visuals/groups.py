import re
from collections import Counter
from decimal import Decimal

from kernel.models import Drawing

VALUE = re.compile(r"[-+\u2212]?\d+(?:\.\d+)?%?")
GROUP_CELLS = 3
LEAST_GROUPS = 2
Rows = list[list[str]]
Series = dict[str, list[tuple[str, Decimal]]]


def _start(row: list[str]) -> int:
    return next((place for place, cell in enumerate(row) if cell.strip()), len(row))


def _filled(row: list[str]) -> int:
    return sum(bool(cell.strip()) for cell in row)


def number_of(text: str) -> Decimal | None:
    bare = text.strip()
    if VALUE.fullmatch(bare) is None:
        return None
    return Decimal(bare.replace("\u2212", "-").rstrip("%"))


def _under_names(rows: Rows) -> Rows:
    is_name = [_start(row) == 0 and _filled(row) == 1 for row in rows]
    is_value = [
        _filled(row) == 2 and _start(row) == 0 and number_of(row[1]) is not None for row in rows
    ]
    after = zip(is_name, [*is_value[1:], False], strict=True)
    if (
        sum(is_name) < LEAST_GROUPS
        or not is_name[0]
        or not all(name or value for name, value in zip(is_name, is_value, strict=True))
        or any(name and not value for name, value in after)
    ):
        return []
    made: Rows = []
    group = ""
    for row, name in zip(rows, is_name, strict=True):
        if name:
            group = row[0]
            continue
        made.append([group, row[0], row[1]])
        group = ""
    return made


def _moved_back(rows: Rows) -> Rows:
    if not rows or _start(rows[0]) or _filled(rows[0]) < GROUP_CELLS:
        return rows
    size, shift, moved = _filled(rows[0]), 0, False
    continued = {0: False}
    made: Rows = []
    for row in rows:
        start = _start(row)
        if start and _filled(row) == size:
            shift, moved = start, True
            continued.setdefault(shift, False)
        elif start == 0:
            shift = 0
        elif start < shift:
            return rows
        continued[shift] |= start == shift + 1
        made.append(row[shift:])
    if not moved or not all(continued.values()):
        return rows
    if any(cell.strip() for row in made for cell in row[size:]):
        return rows
    return [[*row, *[""] * size][:size] for row in made]


def aligned(rows: Rows) -> Rows:
    return _under_names(rows) or _moved_back(rows)


def series(drawing: Drawing) -> Series:
    made: Series = {}
    group = ""
    for row in drawing.rows:
        if len(row) != GROUP_CELLS:
            return {}
        group = row[0] or group
        value = number_of(row[2])
        if value is not None and group and row[1].strip():
            made.setdefault(group, []).append((row[1], value))
    return made


def short_names(drawings: list[Drawing]) -> dict[str, str]:
    groups = dict.fromkeys(group for drawing in drawings for group in series(drawing))
    first = Counter(group.split()[0] for group in groups)
    return {group: name if first[name := group.split()[0]] == 1 else group for group in groups}
