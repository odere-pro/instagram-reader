import re

from kernel.models import Evidence, Spec

TAG_GROUP = re.compile(r"\[([^\]]+)\]")
LINE_TAG = re.compile(r"^\[[^\]]+\] ?")
FRAME_LINE = "[FRAME "

COMMENT_TAG = "COMMENT"
COMMENT_LINE = f"[{COMMENT_TAG}"


def normal_tag(tag: str) -> str:
    return tag.strip().strip("[]").strip().upper()


def cited_tags(text: str) -> list[str]:
    groups = TAG_GROUP.findall(text) or [text]
    return [normal_tag(part) for group in groups for part in group.split(",")]


def tags_known(text: str, known: set[str]) -> bool:
    return all(tag in known for tag in cited_tags(text))


def comment_items(spec: Spec) -> list[tuple[str, str]]:
    return [(f"Comment note {n.text!r}", n.source_tag) for n in spec.comment_notes]


def cited_items(spec: Spec) -> list[tuple[str, str]]:
    return [
        *((f"Insight {i.point!r}", i.source_tag) for i in spec.insights),
        *((f"Term {t.term!r}", t.source_tag) for t in spec.terms),
        *((f"Step {s.action!r}", s.source_tag) for s in spec.steps),
        *((f"Flow stage {s.name!r}", s.source_tag) for s in spec.flow),
        *((f"Link {k.start!r} to {k.end!r}", k.source_tag) for k in spec.links),
        *((f"Example {e.input!r}", e.source_tag) for e in spec.examples),
        *((f"Fact {f.name!r}", f.source_tag) for f in spec.facts),
        *((f"Entity {e.name!r}", e.source_tag) for e in spec.entities),
        *((f"Claim {c.claim!r}", c.source_tag) for c in spec.claims),
        *comment_items(spec),
    ]


def source_tags(spec: Spec) -> list[str]:
    return [source_tag for _, source_tag in cited_items(spec)]


def evidence_texts(evidence: Evidence) -> tuple[str, str]:
    lines = evidence.text.splitlines()
    measured = [LINE_TAG.sub("", line) for line in lines if not line.startswith(FRAME_LINE)]
    notes = [LINE_TAG.sub("", line) for line in lines if line.startswith(FRAME_LINE)]
    return "\n".join(measured).lower(), "\n".join(notes).lower()


def without_comments(evidence: Evidence) -> Evidence:
    lines = [line for line in evidence.text.splitlines() if not line.startswith(COMMENT_LINE)]
    tags = [tag for tag in evidence.tags if not normal_tag(tag).startswith(COMMENT_TAG)]
    return evidence.model_copy(update={"text": "\n".join(lines), "tags": tags})


def evidence_lines(evidence: Evidence) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for line in evidence.text.splitlines():
        found = LINE_TAG.match(line)
        if found:
            pairs.append((found.group().strip(), line[found.end() :].lower()))
    return pairs
