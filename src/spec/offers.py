import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from kernel.models import Spec
from spec.match import holds
from spec.tags import FRAME_LINE, LINE_TAG

COMMENT_LINE = "[COMMENT "
TAG_FIELD = "source_tag"
GAP = r"[^\S\n]+"
UPPER = "A-ZÅÄÖА-ЯІЇЄҐ"
OWN = "my|our|min|mitt|mina|vår|vårt|våra|мій|моя|моє|мої|мою|наш|наша|наше|наші|нашу"
EXTRA = (
    "free|new|paid|full|gratis|ny|nya|nytt|hela"
    "|безкоштовний|безкоштовна|безкоштовне|безкоштовну|новий|нова|нове|нову"
)
OFFER_NOUNS = (
    "masterclass|course|guide|newsletter|checklist|ebook|e-book|template|workshop|webinar"
    "|bootcamp|playbook|community"
    "|kurs|nyhetsbrev|checklista|mall|e-bok|webbinarium"
    "|курс|гайд|розсилка|розсилку|чеклист|чек-лист|шаблон|вебінар|майстер-клас"
)
OFFER = re.compile(
    rf"\b(?i:{OWN}){GAP}(?:(?i:{EXTRA}){GAP})*"
    rf"([{UPPER}][\w-]*(?:{GAP}[\w-]+){{0,2}}?{GAP}(?i:{OFFER_NOUNS}))\b"
)
CALL_VERBS = (
    "comment|type|write|drop|send|kommentera|skriv|skicka"
    "|напиши|напишіть|коментуй|коментуйте|пиши|пишіть|залиш|залишіть"
)
CALL_FILLERS = "me|the|word|ordet|mig|слово|мені"
CALL_PLACES = (
    rf"under|below|down|in{GAP}the{GAP}comments|and{GAP}(?:i|we)\b"
    rf"|nedan|i{GAP}kommentarerna|så{GAP}(?:skickar|får)\b"
    rf"|під|нижче|[ву]{GAP}коментарях|і{GAP}(?:я|ми)\b"
)
CALL = re.compile(
    rf"(?:(?<=\] )|(?<=[.!?] ))(?i:{CALL_VERBS})"
    rf"(?:{GAP}(?i:{CALL_FILLERS})){{0,3}}{GAP}"
    rf"[\"'\u201c\u2018]?([{UPPER}][{UPPER}0-9]{{2,}})\b[\"'\u201d\u2019]?"
    rf"{GAP}(?i:{CALL_PLACES})"
)


def offer_names(evidence_text: str) -> list[str]:
    found = [" ".join(name.lower().split()) for name in OFFER.findall(evidence_text)]
    return list(dict.fromkeys(found))


def author_text(evidence_text: str) -> str:
    lines = evidence_text.splitlines()
    return "\n".join(line for line in lines if not line.startswith(COMMENT_LINE))


def call_words(evidence_text: str) -> list[str]:
    text = author_text(evidence_text)
    content = "\n".join(
        LINE_TAG.sub("", line)
        for line in CALL.sub("", text).splitlines()
        if not line.startswith(FRAME_LINE)
    )
    return [word for word in dict.fromkeys(CALL.findall(text)) if not holds_code(content, word)]


def holds_code(text: str, word: str) -> bool:
    return re.search(rf"(?<![^\W_]){re.escape(word)}(?![^\W_])", text) is not None


def strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, BaseModel):
        yield from strings(value.model_dump())
    elif isinstance(value, dict):
        yield from strings([inner for name, inner in value.items() if name != TAG_FIELD])
    elif isinstance(value, list):
        for inner in value:
            yield from strings(inner)


@dataclass(frozen=True)
class Promotion:
    offers: list[str]
    words: list[str]


def names_offer(value: Any, promotion: Promotion) -> bool:
    return any(
        any(holds(text.lower(), offer) for offer in promotion.offers)
        or any(holds_code(text, word) for word in promotion.words)
        for text in strings(value)
    )


def without_offers(spec: Spec, evidence_text: str) -> tuple[Spec, list[str]]:
    offers = Promotion(offer_names(author_text(evidence_text)), call_words(evidence_text))
    if not (offers.offers or offers.words):
        return spec, []
    insights = [
        insight.model_copy(
            update={"details": [d for d in insight.details if not names_offer(d, offers)]}
        )
        for insight in spec.insights
    ]
    dropped = sum(
        len(before.details) - len(after.details)
        for before, after in zip(spec.insights, insights, strict=True)
    )
    update: dict[str, list] = {}
    for name, items in spec.model_copy(update={"insights": insights}):
        if not isinstance(items, list):
            continue
        update[name] = [item for item in items if not names_offer(item, offers)]
        dropped += len(items) - len(update[name])
    if not dropped:
        return spec, []
    noun = "item" if dropped == 1 else "items"
    note = f"Dropped {dropped} {noun} that name the offer of the author"
    return spec.model_copy(update=update), [note]
