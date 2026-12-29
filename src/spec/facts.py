import re

from kernel.models import Claim, Evidence, Fact
from spec.amounts import IN_THOUSANDS, THOUSANDS, holds_value, missing_amounts, unit_differs
from spec.match import holds
from spec.number_words import LANGUAGE_LINE, speech_in_digits
from spec.tags import evidence_texts

PACK_MARKS = ("<evidence>", "</evidence>", LANGUAGE_LINE)
CELL_BREAK = " | "
LEAST_CUTS = 2
SEPARATORS = re.compile(r"[\s_]+|(?<=[^\W\d_])-(?=[^\W\d_])|[.,;:]+$")


def grounds(evidence: Evidence) -> tuple[str, str]:
    lines = [line for line in evidence.text.splitlines() if not line.startswith(PACK_MARKS)]
    return evidence_texts(evidence.model_copy(update={"text": "\n".join(lines)}))


def with_spoken(measured: str, evidence: Evidence) -> str:
    return "\n".join(filter(None, [measured, speech_in_digits(evidence)]))


def same_text(text: str) -> str:
    return SEPARATORS.sub("", THOUSANDS.sub("", text.lower()))


def fact_key(fact: Fact) -> tuple[str, str]:
    value, unit = same_text(fact.value), same_text(fact.unit)
    return same_text(fact.name), value if value.endswith(unit) else value + unit


def holds_thousands(source: str, fact: Fact) -> bool:
    return IN_THOUSANDS.match(fact.unit) is not None and holds(source, f"{fact.value}k")


def supports(source: str, fact: Fact) -> bool:
    held = holds_value(source, fact.value) or holds_thousands(source, fact)
    return held and not unit_differs(source, fact)


def readings(value: str, source: str) -> list[str]:
    start = re.escape(value.strip().lower())
    lines = source.lower().replace(CELL_BREAK, " ")
    found = re.findall(rf"^{start}\S*", lines, re.MULTILINE)
    return sorted({text.rstrip(".") for text in found}, key=len)


def is_covered(value: str, source: str) -> bool:
    seen = readings(value, source)
    if not seen:
        return False
    whole = seen[-1]
    inside = [
        text
        for text in seen[:-1]
        if whole.startswith(text) and text[-1].isalpha() and whole[len(text)].isalpha()
    ]
    return len(inside) >= LEAST_CUTS


def is_cut(fact: Fact, whole: Fact, source: str) -> bool:
    short, longer = fact.value.strip(), whole.value.strip()
    if short == longer or not longer.startswith(short) or not longer[len(short)].isalnum():
        return False
    return same_text(fact.name) == same_text(whole.name) or is_covered(short, source)


def whole_text(value: str, source: str) -> str:
    seen = [text for text in readings(value, source) if len(text) > len(value.strip())]
    if len(seen) > 1 and seen[-1][:-1] == seen[-2]:
        seen.pop()
    return seen[-1] if seen else value


def without_cut_commands(facts: list[Fact], source: str) -> tuple[list[Fact], list[str]]:
    commands = [fact for fact in facts if fact.kind == "command"]
    cut = [fact for fact in commands if any(is_cut(fact, one, source) for one in commands)]
    kept: list[Fact] = []
    remarks: list[str] = []
    for fact in facts:
        if fact in cut:
            continue
        joined = any(is_cut(one, fact, source) for one in cut)
        if fact in commands and (joined or is_covered(fact.value, source)):
            fact = fact.model_copy(update={"value": whole_text(fact.value, source)})
            remarks.append(f"The screen cuts the command {fact.value!r}: check the frame")
        kept.append(fact)
    return kept, remarks


def drop_remark(label: str, fact: Fact, sources: tuple[str, str]) -> str:
    if any(holds(source, fact.value) for source in sources):
        unit = f" {fact.unit!r}" if fact.unit else ""
        return f"Dropped fact {label}{unit}: the evidence gives the number another unit"
    return f"Dropped fact {label}: the evidence does not hold the value"


def ground_facts(facts: list[Fact], measured: str, notes: str) -> tuple[list[Fact], list[str]]:
    kept: list[Fact] = []
    seen: set[tuple[str, str]] = set()
    remarks: list[str] = []
    for fact in facts:
        key = fact_key(fact)
        if key in seen:
            continue
        seen.add(key)
        label = f"{fact.name!r} = {fact.value!r}"
        if supports(measured, fact):
            kept.append(fact)
        elif supports(notes, fact):
            kept.append(fact)
            remarks.append(f"Fact {label} has support in a frame note only: check the frame")
        else:
            remarks.append(drop_remark(label, fact, (measured, notes)))
    return kept, remarks


def ground_thresholds(claims: list[Claim], everything: str) -> tuple[list[Claim], list[str]]:
    kept_claims: list[Claim] = []
    remarks: list[str] = []
    for claim in claims:
        if not missing_amounts(everything, claim.pass_threshold):
            kept_claims.append(claim)
            continue
        kept_claims.append(claim.model_copy(update={"pass_threshold": ""}))
        remarks.append(
            f"Removed the pass threshold {claim.pass_threshold!r} of the claim "
            f"{claim.claim!r}: the evidence does not hold the number"
        )
    return kept_claims, remarks
