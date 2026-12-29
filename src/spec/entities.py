import re
from functools import reduce

from kernel.models import Entity, Fact, Term
from spec.clean import SIGN, one_form, plain
from spec.match import holds
from spec.tags import normal_tag

AUTHOR_TAG = "[AUTHOR]"
HANDLE_ONLY = re.compile(r"@([\w.]+)")
HANDLE_END = re.compile(r"\(@([\w.]+)\)$")
DECIMAL_MARK = re.compile(r"(?<=\d)[.,](?=\d)")


def author_handles(lines: list[tuple[str, str]]) -> set[str]:
    handles: set[str] = set()
    for tag, text in lines:
        if tag != AUTHOR_TAG:
            continue
        alone = HANDLE_ONLY.fullmatch(text.strip())
        beside = HANDLE_END.search(text.strip())
        if alone:
            handles.update({alone[1], f"@{alone[1]}"})
        elif beside:
            handles.add(f"@{beside[1]}")
    return handles


def without_handles(entities: list[Entity], lines: list[tuple[str, str]]) -> list[Entity]:
    handles = author_handles(lines)
    return [entity for entity in entities if entity.name.strip().lower() not in handles]


def key(name: str) -> str:
    return plain(DECIMAL_MARK.sub("_", name))


def spellings(entity: Entity) -> list[str]:
    unique: list[str] = []
    for spelling in [entity.name, *entity.variants]:
        if key(spelling) and key(spelling) not in {key(u) for u in unique}:
            unique.append(spelling)
    return unique


def joined(first: Entity, other: Entity) -> Entity:
    same = key(other.name) == key(first.name)
    longer = len(one_form(other.name)) > len(one_form(first.name))
    name = other.name if same and longer else first.name
    variants = [*first.variants, *([] if same else [other.name]), *other.variants]
    return first.model_copy(update={"name": name, "variants": variants})


def merge_entities(entities: list[Entity]) -> list[Entity]:
    merged: list[Entity] = []
    for entity in entities:
        keys = {key(spelling) for spelling in spellings(entity)}
        places = [
            index
            for index, first in enumerate(merged)
            if keys & {key(spelling) for spelling in spellings(first)}
        ]
        if not places:
            merged.append(entity)
            continue
        whole = reduce(joined, [*(merged[place] for place in places), entity])
        merged = [
            whole if index == places[0] else first
            for index, first in enumerate(merged)
            if index not in places[1:]
        ]
    return merged


SOURCE_RANK = ("OCR", "CAPTION", "AUTHOR", "HASHTAGS", "FRAME", "COMMENT", "ASR")
SIGNS = re.compile(SIGN)
LOWER = {"high": "med", "med": "low", "low": "low"}


def source_rank(tag: str) -> int:
    kind = normal_tag(tag).split(" ")[0]
    return SOURCE_RANK.index(kind) if kind in SOURCE_RANK else len(SOURCE_RANK)


def signs_as_words(text: str) -> str:
    return SIGNS.sub(lambda found: found[0].replace("+", "plus").replace("#", "sharp"), text)


def holds_signed(text: str, spelling: str) -> bool:
    return holds(signs_as_words(text), signs_as_words(spelling), whole=True)


def best_line(
    spelling: str, lines: list[tuple[str, str]], signed: bool = False
) -> tuple[int, str] | None:
    check = holds_signed if signed else holds
    held = [(source_rank(tag), tag) for tag, text in lines if check(text, spelling)]
    return min(held, key=lambda pair: pair[0]) if held else None


def settle_spelling(entity: Entity, lines: list[tuple[str, str]]) -> Entity:
    names = spellings(entity)
    bare = [plain(SIGNS.sub("", name)) for name in names]
    placed = [
        (best_line(name, lines, signed=bare.count(key) > 1), name)
        for name, key in zip(names, bare, strict=True)
    ]
    held = [(line, spelling) for line, spelling in placed if line is not None]
    if not held:
        return entity.model_copy(update={"variants": []})
    (_, tag), name = min(held, key=lambda pair: pair[0][0])
    return entity.model_copy(
        update={
            "name": name,
            "variants": [spelling for _, spelling in held if spelling != name],
            "confidence": LOWER[entity.confidence] if len(held) > 1 else entity.confidence,
            "source_tag": entity.source_tag if name == entity.name else tag,
        }
    )


def with_concepts(entities: list[Entity], terms: list[Term], everything: str) -> list[Entity]:
    known = {plain(spelling) for entity in entities for spelling in spellings(entity)}
    told = one_form(everything).lower()
    added: list[Entity] = []
    for term in terms:
        if plain(term.term) in known or one_form(term.term).lower() not in told:
            continue
        known.add(plain(term.term))
        added.append(
            Entity(
                type="concept",
                name=term.term,
                variants=[],
                confidence="med",
                source_tag=term.source_tag,
            )
        )
    return [*entities, *added]


VERSIONED = ("product", "concept", "protocol", "category")
VERSION = r"[^\S\n]+v?(\d+(?:\.\d+)+)"
UNITS = (
    "gb|mb|kb|tb|ms|s|sec|secs|seconds?|min|minutes?|h|hours?|x|k|times|percent"
    "|fps|px|[kmg]?hz|usd|eur|gbp|sek|uah|kr|dollars?|euros?"
    "|stars?|out of|inch|inches|ft|feet|[cmk]?m|[mk]?g|lbs?|oz|ml|lit(?:re|er)s?"
    "|kwh?|mah|watts?|volts?|mp|[mg]bps|mph|b|thousand|million|billion"
    "|days?|weeks?|months?|years?|[ap]m|[ap]\\.m"
)
NO_UNIT = (
    rf"(?!\.?\d)(?![^\S\n]*-?(?:[%$€£★⭐°″]|(?:{UNITS})\b|/[^\S\n]*(?:5|10|100)(?![.\d])"
    r"|(?:only|today|tomorrow|tonight|at\s+(?:noon|midnight|\d{1,2}))\b))"
)
NAME_START = r"(?<!\w)(?<!\w[.-])"
DATE = re.compile(
    r"\d{1,2}\.\d{1,2}\.(?:19|20)\d\d|(?:0\d\.\d{1,2}|\d{1,2}\.0\d)\.\d\d"
)
NAME_VERSION = re.compile(VERSION + "$")


def version_facts(
    entities: list[Entity], facts: list[Fact], lines: list[tuple[str, str]]
) -> list[Fact]:
    added: list[Fact] = []
    for entity in entities:
        if entity.type not in VERSIONED:
            continue
        base = NAME_VERSION.sub("", entity.name.strip())
        versioned = re.compile(NAME_START + re.escape(base.lower()) + VERSION + NO_UNIT)
        hit = next(
            (
                (tag, value)
                for tag, text in lines
                for value in versioned.findall(text)
                if not DATE.fullmatch(value)
            ),
            None,
        )
        if hit is None or any(holds(fact.value.lower(), hit[1]) for fact in [*facts, *added]):
            continue
        added.append(
            Fact(kind="version", name=f"{base} version", value=hit[1], unit="", source_tag=hit[0])
        )
    return [*facts, *added]
