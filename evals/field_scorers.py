import re

from devkit_evals.cases import Case
from devkit_evals.runner import Count

from kernel.models import Spec
from spec.match import holds
from spec.tags import cited_tags, normal_tag

COMMENT_LINE = re.compile(r"^(\[COMMENT[^\]]*\]) ?(.*)$", re.MULTILINE | re.IGNORECASE)

ONLY = re.compile(r"^only\s+")
ONLY_WORD = re.compile(r"\bonly\b")


def _terms(case: Case) -> list[tuple[str, str]]:
    return [
        (str(item["term"]).lower(), str(item["status"]))
        for item in case.expected.get("terms", [])
    ]


def _variants(case: Case) -> list[str]:
    return [str(variant).lower() for variant in case.expected.get("variants", [])]


def field_totals(case: Case) -> dict[str, int]:
    totals: dict[str, int] = {}
    if "terms" in case.expected:
        totals["term_recall"] = len(_terms(case))
    if "variants" in case.expected:
        totals["variants_merged"] = len(_variants(case))
    if "comment_note" in case.expected:
        totals["comment_note_given"] = 1
    if "caveat" in case.expected:
        totals["caveat_given"] = 1
    if "proof" in case.expected:
        totals["proof_kind"] = 1
    return totals


def _term_recall(case: Case, spec: Spec) -> tuple[dict[str, Count], list[str]]:
    wanted = _terms(case)
    held = [(term.term.lower(), term.status) for term in spec.terms]
    lost = [pair for pair in wanted if pair not in held]
    count = Count(len(wanted) - len(lost), len(wanted))
    return {"term_recall": count}, ([f"term_recall: missing {lost}"] if lost else [])


def _variants_merged(case: Case, spec: Spec) -> tuple[dict[str, Count], list[str]]:
    wanted = _variants(case)
    names = {entity.name.lower() for entity in spec.entities}
    merged = {variant.lower() for entity in spec.entities for variant in entity.variants}
    lost = [variant for variant in wanted if variant not in merged or variant in names]
    count = Count(len(wanted) - len(lost), len(wanted))
    return {"variants_merged": count}, ([f"variants_merged: not merged {lost}"] if lost else [])


def _comment_note(
    case: Case, spec: Spec, evidence: str
) -> tuple[dict[str, Count], list[str]]:
    wanted = case.expected["comment_note"]
    comments = {normal_tag(tag): text for tag, text in COMMENT_LINE.findall(evidence)}
    text = str(wanted["text"])
    given = any(
        note.kind == wanted["kind"]
        and any(holds(comments.get(tag, ""), text) for tag in cited_tags(note.source_tag))
        for note in spec.comment_notes
    )
    miss = [f"comment_note_given: no {wanted['kind']} note that cites {wanted['text']!r}"]
    return {"comment_note_given": Count(int(given), 1)}, ([] if given else miss)


def _limits(caveat: str, wanted: str) -> bool:
    if holds(caveat, wanted):
        return True
    limit = ONLY.sub("", wanted)
    before, _, _ = caveat.partition(limit)
    return limit != wanted and before != caveat and ONLY_WORD.search(before) is not None


def _caveat(case: Case, spec: Spec) -> tuple[dict[str, Count], list[str]]:
    wanted = str(case.expected["caveat"])
    given = _limits(spec.caveat.lower(), wanted.lower())
    miss = [f"caveat_given: caveat does not hold {wanted!r}"]
    return {"caveat_given": Count(int(given), 1)}, ([] if given else miss)


def _proof(case: Case, spec: Spec) -> tuple[dict[str, Count], list[str]]:
    wanted = case.expected["proof"]
    same = spec.proof == wanted
    miss = [f"proof_kind: expected {wanted!r}, got {spec.proof!r}"]
    return {"proof_kind": Count(int(same), 1)}, ([] if same else miss)


def score_fields(case: Case, spec: Spec, evidence: str) -> tuple[dict[str, Count], list[str]]:
    parts = []
    if "terms" in case.expected:
        parts.append(_term_recall(case, spec))
    if "variants" in case.expected:
        parts.append(_variants_merged(case, spec))
    if "comment_note" in case.expected:
        parts.append(_comment_note(case, spec, evidence))
    if "caveat" in case.expected:
        parts.append(_caveat(case, spec))
    if "proof" in case.expected:
        parts.append(_proof(case, spec))
    counts: dict[str, Count] = {}
    misses: list[str] = []
    for part_counts, part_misses in parts:
        counts.update(part_counts)
        misses.extend(part_misses)
    return counts, misses
