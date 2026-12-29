import re
from typing import Literal

from kernel.models import Confidence, Entity, Evidence
from spec.offers import offer_names

CAPTION = "[CAPTION]"
AUTHOR_LINES = ("[CAPTION]", "[ASR", "[OCR")
SENTENCE_END = re.compile(r"[.!?…:\n]+")
PART_END = re.compile(r"[,;()\"«»\u201c\u201d]|\s[-\u2013\u2014]\s")
WORD = re.compile(r"[^\W\d_][\w'\u2019-]*")
ADDED_CONFIDENCE: Confidence = "med"
NameType = Literal["person", "organization", "product", "place"]


def is_name_word(word: str) -> bool:
    return bool(WORD.fullmatch(word)) and len(word) > 1 and word[0].isupper() and word[1].islower()


def lines_of(evidence: Evidence, starts: tuple[str, ...]) -> list[str]:
    lines = [line for line in evidence.text.splitlines() if line.startswith(starts)]
    return [line.split("] ", 1)[1] for line in lines if "] " in line]


def runs_of(part: str) -> list[list[str]]:
    runs: list[list[str]] = [[]]
    for word in part.split():
        if is_name_word(word):
            runs[-1].append(word)
        else:
            runs.append([])
    return runs


def repeated(word: str, told: list[str]) -> bool:
    return told.count(word) > 1 and word.lower() not in told


def names_of_sentence(sentence: str, told: list[str]) -> list[str]:
    names: list[str] = []
    first = sentence.split()[:1]
    for turn, part in enumerate(PART_END.split(sentence)):
        for run in runs_of(part):
            starts_sentence = turn == 0 and run[:1] == first
            if len(run) > 1 or (run and (not starts_sentence or repeated(run[0], told))):
                names.append(" ".join(run))
    return names


def caption_names(evidence: Evidence) -> list[str]:
    told = WORD.findall(" ".join(lines_of(evidence, AUTHOR_LINES)))
    names: list[str] = []
    for caption in lines_of(evidence, (CAPTION,)):
        for sentence in SENTENCE_END.split(caption):
            names += names_of_sentence(sentence, told)
    return list(dict.fromkeys(names))


def words_of(text: str) -> set[str]:
    return {word.lower() for word in WORD.findall(text)}


def holds(entity: Entity, name: str) -> bool:
    wanted = words_of(name)
    spellings = [words_of(text) for text in (entity.name, *entity.variants)]
    shorter = entity.type == "person"
    return any(
        spelling and (wanted <= spelling or (shorter and spelling <= wanted))
        for spelling in spellings
    )


def is_offer(name: str, offers: list[set[str]]) -> bool:
    wanted = words_of(name)
    return any(offer <= wanted or wanted <= offer for offer in offers)


def left_out(entities: list[Entity], evidence: Evidence) -> list[str]:
    offers = [words_of(offer) for offer in offer_names(evidence.text)]
    return [
        name
        for name in caption_names(evidence)
        if not is_offer(name, offers) and not any(holds(entity, name) for entity in entities)
    ]


def entity_of(name: str, kind: NameType) -> Entity:
    return Entity(
        type=kind, name=name, variants=[], confidence=ADDED_CONFIDENCE, source_tag=CAPTION
    )
