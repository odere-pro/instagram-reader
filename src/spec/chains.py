import re
from itertools import pairwise

from kernel.models import Evidence, FlowStep, Link
from spec.clean import plain
from spec.tags import FRAME_LINE, LINE_TAG

COUNT_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
COUNTS = {**COUNT_WORDS, **{str(count): count for count in COUNT_WORDS.values()}}
BOXES = re.compile(rf"\b({'|'.join(COUNTS)}) (?:boxes|stages|steps)\b[^:.]*:\s*", re.IGNORECASE)
ARROW = re.compile(r"\s*(?:->|\u2192)\s*")
TEXT_BREAK = re.compile(r"[:;.!?](?:\s|$)")
MOST_WORDS = 6


def _is_label(text: str) -> bool:
    return bool(plain(text)) and len(text.split()) <= MOST_WORDS and not TEXT_BREAK.search(text)


def _first_name(text: str, names: list[str]) -> str:
    starts = (name for name in names if re.match(rf"{re.escape(name)}(?!\w)", text, re.IGNORECASE))
    return next(starts, "")


def _chains(note: str, names: list[str]) -> list[list[str]]:
    spelled = {plain(name): name for name in names}
    chains: list[list[str]] = []
    for found in BOXES.finditer(note):
        count = COUNTS[found[1].lower()]
        parts = ARROW.split(note[found.end() :])
        inner, rest = parts[: count - 1], parts[count - 1 :]
        last = _first_name(rest[0], names) if rest else ""
        goes_on = len(rest) > 1 and _is_label(rest[0])
        if last and not goes_on and all(map(_is_label, inner)):
            chains.append([*(spelled.get(plain(part), part) for part in inner), last])
    return chains


def with_chains(
    links: list[Link], flow: list[FlowStep], evidence: Evidence
) -> tuple[list[Link], list[str]]:
    ends = [name for link in links for name in (link.start, link.end)]
    known = dict.fromkeys([*ends, *(stage.name for stage in flow)])
    names = sorted(filter(plain, known), key=len, reverse=True)
    seen = {(plain(link.start), plain(link.end)) for link in links}
    added: list[Link] = []
    remarks: list[str] = []
    for line in evidence.text.splitlines():
        if not line.startswith(FRAME_LINE):
            continue
        note = LINE_TAG.sub("", line)
        tag = line.removesuffix(note).strip()
        for chain in _chains(note, names):
            new = [pair for pair in pairwise(chain) if tuple(map(plain, pair)) not in seen]
            if not new:
                continue
            seen.update((plain(start), plain(end)) for start, end in new)
            added.extend(Link(start=a, end=b, label="", source_tag=tag) for a, b in new)
            shown = " -> ".join(map(repr, chain))
            remarks.append(f"Added the arrows of {shown} from a frame note: check the frame")
    return [*added, *links], remarks
