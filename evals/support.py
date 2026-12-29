import re

from devkit_evals.runner import Count
from pydantic import BaseModel, ConfigDict

from kernel.models import Claim, Fact, Spec
from spec.match import holds
from spec.number_words import NUMBER_WORDS
from spec.tags import cited_tags, normal_tag

NUMBER = re.compile(r"\d*(?:[.,]\d+)+|\d+")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+")
WORD = re.compile(r"[^\W\d_]{4,}")
PLACEHOLDER = re.compile(r"\W*(?:n/?a|none|unknown|not stated.*|tbd|todo|null)?\W*", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
PACK_LINE = re.compile(r"^(\[[^\]]+\]) ?(.*)$", re.MULTILINE)
SPOKEN = re.compile(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)*")
LANGUAGE_TAG = "LANG"
ENGLISH = "en"
CLAIM_SHARE = 0.5
SPOKEN_NUMBERS = {word: n for words in NUMBER_WORDS.values() for word, n in words.items()}


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spec: Spec
    raw_facts: list[Fact]
    first_model: bool


def _exact(number: str) -> str:
    plain = number.replace(",", "") if THOUSANDS.fullmatch(number) else number.replace(",", ".")
    return f"0{plain}" if plain.startswith(".") else plain


def numbers(text: str) -> set[str]:
    return {_exact(number) for number in NUMBER.findall(text)}


def spoken_numbers(text: str) -> set[str]:
    words = [word.replace("\u2019", "'") for word in SPOKEN.findall(text.lower())]
    return {SPOKEN_NUMBERS[word] for word in words if word in SPOKEN_NUMBERS}


def states(text: str, value: str) -> bool:
    wanted, written = numbers(value), numbers(text)
    if wanted <= written:
        return holds(text.lower(), value)
    units = [word for word in SPOKEN.findall(value) if not holds(text.lower(), word)]
    return wanted <= written | spoken_numbers(text) and not units


def is_placeholder(text: str) -> bool:
    return PLACEHOLDER.fullmatch(text) is not None


def pack_lines(evidence: str) -> dict[str, str]:
    rows: dict[str, list[str]] = {}
    for tag, text in PACK_LINE.findall(evidence):
        rows.setdefault(normal_tag(tag), []).append(text.lower())
    return {tag: "\n".join(texts) for tag, texts in rows.items()}


def cites(lines: dict[str, str], source_tag: str, texts: list[str]) -> bool:
    cited = " ".join(lines.get(tag, "") for tag in cited_tags(source_tag))
    wanted = [part for text in texts for part in (WORD.findall(text.lower()) or [text])]
    if any(holds(cited, part) for part in wanted):
        return True
    bare = [numbers(text) for text in texts if not WORD.findall(text)]
    return any(found and found <= spoken_numbers(cited) for found in bare)


def claim_supported(claim: Claim, evidence: str, same_language: bool) -> bool:
    text = evidence.lower()
    if not numbers(claim.claim) <= numbers(text) | spoken_numbers(text):
        return False
    known = set(WORD.findall(text))
    parts = [set(WORD.findall(part.lower())) for part in SENTENCE_END.split(claim.claim)]
    return not same_language or all(
        len(words & known) >= CLAIM_SHARE * len(words) for words in parts
    )


def score_support(spec: Spec, evidence: str) -> tuple[dict[str, Count], list[str]]:
    lines = pack_lines(evidence)
    cited = [
        *((e.source_tag, [e.name, *e.variants]) for e in spec.entities),
        *((f.source_tag, [f.value]) for f in spec.facts),
    ]
    unheld = [texts[0] for tag, texts in cited if not cites(lines, tag, texts)]
    same_language = lines.get(LANGUAGE_TAG, ENGLISH) == ENGLISH
    invented = [
        c.claim for c in spec.claims if not claim_supported(c, evidence, same_language)
    ]
    counts = {
        "tags_supported": Count(len(cited) - len(unheld), len(cited)),
        "claims_supported": Count(len(spec.claims) - len(invented), len(spec.claims)),
    }
    misses = [
        *([f"tags_supported: the cited line does not hold {unheld}"] if unheld else []),
        *([f"claims_supported: the evidence does not hold {invented}"] if invented else []),
    ]
    return counts, misses
