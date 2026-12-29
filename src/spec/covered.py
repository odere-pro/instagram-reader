import re
from dataclasses import dataclass
from itertools import takewhile

LETTERS = re.compile(r"[^\W_]+")
CELL_BREAK = " | "
GAP = "[...]"
ELLIPSIS = "\u2026"
LEAST_SHARED = 3
MOST_ADDED = 8


@dataclass(frozen=True)
class Part:
    text: str
    sure: str


Line = tuple[Part, ...]


def letters(text: str) -> str:
    return "".join(LETTERS.findall(text.lower()))


def _shared(text: str, other: str) -> int:
    pairs = zip(letters(text), letters(other), strict=False)
    return sum(1 for _ in takewhile(lambda pair: pair[0] == pair[1], pairs))


def _best(texts: list[str]) -> Part:
    def rank(place: int) -> tuple[int, int, int]:
        others = [other for at, other in enumerate(texts) if at != place]
        shared = max((_shared(texts[place], other) for other in others), default=0)
        size = len(letters(texts[place]))
        return (shared if shared >= LEAST_SHARED else 0, texts[place].count(" "), size)

    if not texts:
        return Part("", "")
    best = max(range(len(texts)), key=rank)
    shared, _, size = rank(best)
    return Part(texts[best], letters(texts[best])[: shared or size])


def whole_line(readings: list[str]) -> Line:
    cells = [reading.strip().split(CELL_BREAK) for reading in readings]
    left = _best([row[0] for row in cells])
    mirrored = _best([row[-1][::-1] for row in cells if len(row) > 1])
    right = Part(mirrored.text[::-1], mirrored.sure[::-1])
    if right.sure in letters(left.text):
        return (left,)
    return (left, right)


def shown(line: Line) -> str:
    return f" {GAP} ".join(part.text for part in line)


def _repairs(text: str, part: Part) -> bool:
    said = letters(text)
    return part.sure in said and len(said) <= len(letters(part.text)) + MOST_ADDED


def repaired(texts: list[str], lines: list[Line]) -> str:
    if len(texts) != len(lines):
        return ""
    for text, line in zip(texts, lines, strict=True):
        parts = text.split(GAP)
        if len(parts) != len(line) or not all(map(_repairs, parts, line)):
            return ""
    return " ".join(" ".join(texts).replace(GAP, ELLIPSIS).split())
