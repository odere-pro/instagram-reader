import re

from kernel.models import Evidence, Spec
from spec.entities import source_rank
from spec.match import holds
from spec.tags import cited_tags, evidence_lines, normal_tag

ITEM_TEXTS = {
    "insights": ("point", "details"),
    "terms": ("term",),
    "steps": ("action",),
    "flow": ("name",),
    "links": ("start", "end"),
    "examples": ("input",),
    "facts": ("value",),
    "entities": ("name",),
    "claims": ("claim",),
}
WORD = re.compile(r"[^\W_]{3,}|\d+")
SPEECH_TIME = re.compile(r"ASR (\d+):(\d\d)")
LONGEST_SPEECH_S = 15
ENOUGH_WORDS = 2
ENOUGH_SHARE = 0.6
REMARK_END = "item(s): the evidence does not hold the cited tag"


def item_text(item, names: tuple[str, ...]) -> str:
    parts: list[str] = []
    for name in names:
        value = getattr(item, name)
        parts.extend(value if isinstance(value, list) else [value])
    return " ".join(parts)


def supporting_tag(text: str, lines: list[tuple[str, str]]) -> str:
    held = [tag for tag, line in lines if holds(line, text)]
    if held:
        return min(held, key=source_rank)
    words = set(WORD.findall(text.lower()))
    shared = [(len(words & set(WORD.findall(line))), tag) for tag, line in lines]
    count, tag = max(shared, key=lambda pair: (pair[0], -source_rank(pair[1])), default=(0, ""))
    return tag if count >= ENOUGH_WORDS and count >= ENOUGH_SHARE * len(words) else ""


def seconds(tag: str) -> int | None:
    found = SPEECH_TIME.fullmatch(tag)
    return int(found[1]) * 60 + int(found[2]) if found else None


def real_tag(tag: str, known: list[str]) -> str:
    if tag in known:
        return tag
    moment = seconds(tag)
    if moment is None:
        return ""
    starts = [(start, name) for name in known if (start := seconds(name)) is not None]
    before = [pair for pair in starts if 0 <= moment - pair[0] <= LONGEST_SPEECH_S]
    return max(before)[1] if before else ""


def settle_tags(spec: Spec, evidence: Evidence) -> tuple[Spec, list[str]]:
    lines = evidence_lines(evidence)
    known = [normal_tag(tag) for tag in evidence.tags]
    changed = 0
    update: dict[str, list] = {}
    for field, names in ITEM_TEXTS.items():
        settled = []
        for item in getattr(spec, field):
            cited = cited_tags(item.source_tag)
            real = list(dict.fromkeys(filter(None, (real_tag(tag, known) for tag in cited))))
            if all(tag in known for tag in cited):
                settled.append(item)
                continue
            joined = " ".join(f"[{tag}]" for tag in real)
            source_tag = joined or supporting_tag(item_text(item, names), lines)
            changed += bool(source_tag)
            settled.append(item.model_copy(update={"source_tag": source_tag or item.source_tag}))
        update[field] = settled
    if not changed:
        return spec, []
    return spec.model_copy(update=update), [f"Changed the source tag of {changed} {REMARK_END}"]
