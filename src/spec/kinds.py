import re

from kernel.models import Fact, Spec
from spec.actions import NO_PROOF
from spec.amounts import exact
from spec.clean import plain
from spec.tags import cited_tags, normal_tag

CAPTION_TAG = "[CAPTION]"
JOB = (
    r"(?:manager|owner|designer|marketer|marketing|engineer|lead|leader|director|analyst"
    r"|specialist|team|role|job)s?"
)
LAUNCH = re.compile(
    rf"\b(?:new|latest)\s+(?:drop|collection|arrivals?|merch|product(?!\s+{JOB}\b)|launch)\b"
    r"|\b(?:drops|launches|launching|restocked|on\s+sale)\s+(?:soon|now|today|tomorrow)\b"
    r"|\b(?<!\bhow to )(?:shop|buy|order|pre-?order)\s+(?:it\s+)?(?:now|here|today)\b"
)
MEASURE = re.compile(r"\s*(\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:[.,]\d+)?)\s*(.*)")
COMPARED = 2
SIGN_UNITS = {"%": "percent"}
LENGTH = re.compile(
    r"(?:[mck]?m|in|ft|(?:milli|centi|kilo)?met(?:er|re)s?|inch|inches|foot|feet)(?![^\W\d_])"
)
DIMENSIONS = {
    "width": re.compile(r"\b(?:width|wide)\b"),
    "depth": re.compile(r"\b(?:depth|deep)\b"),
    "height": re.compile(r"\b(?:height|high|tall)\b"),
    "length": re.compile(r"\b(?:length|long)\b"),
    "thickness": re.compile(r"\b(?:thickness|thick)\b"),
}
COMPARISON = re.compile(r"\b(?:before|after|baseline|benchmark|versus|vs)\b")
TYPE_REMARK = "Changed the type from other to product_promo: the caption announces a product"
TRIP = re.compile(
    r"\b(?:trips?|travel(?:s|ed|led|ing|ling)?|journey|itinerary|sightseeing|backpack(?:ing)?"
    r"|ferr(?:y|ies)|boat|flights?|flew|drove|hik(?:e|ed|ing)|slept|stayed|nights?|weekend"
    r"|hotel|hostel|camp(?:ed|ing|site)|beach|harbou?r|island|sunrise|sunset"
    r"|visit(?:ed|ing)?|arrived|landed)\b"
)
AUTHOR_TAGS = ("[CAPTION]", "[ASR", "[OCR")
PLACE = "place"
TRIP_REMARK = "Changed the type from other to travel: the Reel names places and tells of a trip"


def settle_type(spec: Spec, lines: list[tuple[str, str]]) -> tuple[Spec, list[str]]:
    caption = " ".join(text for tag, text in lines if tag == CAPTION_TAG)
    if spec.content_type != "other":
        return spec, []
    if LAUNCH.search(caption):
        return spec.model_copy(update={"content_type": "product_promo"}), [TYPE_REMARK]
    told = " ".join(text for tag, text in lines if tag.startswith(AUTHOR_TAGS))
    places_only = bool(spec.entities) and all(e.type == PLACE for e in spec.entities)
    if places_only and TRIP.search(told):
        return spec.model_copy(update={"content_type": "travel"}), [TRIP_REMARK]
    return spec, []


def unit_of(text: str) -> str:
    return plain(text) or SIGN_UNITS.get(text.strip(), "")


def dimension(fact: Fact, unit: str) -> str:
    if not LENGTH.fullmatch(unit):
        return ""
    told = f"{fact.name} {fact.value}".lower()
    return next((name for name, words in DIMENSIONS.items() if words.search(told)), "")


def measure(fact: Fact) -> tuple[str, str]:
    found = MEASURE.fullmatch(fact.value)
    if not found:
        return "", ""
    return exact(found.group(1)), unit_of(fact.unit) or unit_of(found.group(2))


def compared_units(facts: list[Fact]) -> dict[str, int]:
    values: dict[str, dict[str, set[str]]] = {}
    for fact in facts:
        number, unit = measure(fact)
        if unit:
            sides = values.setdefault(unit, {"": set()})
            sides.setdefault(dimension(fact, unit), set()).add(number)
    counts = {
        unit: max(len(sides[""] | held) for held in sides.values())
        for unit, sides in values.items()
    }
    return {unit: count for unit, count in counts.items() if count >= COMPARED}


def compared_facts(facts: list[Fact], lines: list[tuple[str, str]]) -> list[Fact]:
    tags = {normal_tag(tag) for tag, text in lines if COMPARISON.search(text)}
    return [fact for fact in facts if tags & set(cited_tags(fact.source_tag))]


def settle_proof(spec: Spec, lines: list[tuple[str, str]]) -> tuple[Spec, list[str]]:
    if not spec.claims:
        return spec, []
    if spec.proof in NO_PROOF:
        units = compared_units(spec.facts)
    elif spec.proof == "screen_recording":
        units = compared_units(compared_facts(spec.facts, lines))
    else:
        return spec, []
    if not units:
        return spec, []
    unit, count = next(iter(units.items()))
    remark = (
        f"Changed the proof from {spec.proof} to numbers: "
        f"the source shows {count} values in {unit}"
    )
    return spec.model_copy(update={"proof": "numbers"}), [remark]
