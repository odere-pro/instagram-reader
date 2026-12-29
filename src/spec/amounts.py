import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from kernel.models import Fact, Spec
from spec.match import holds

NUMBER = r"(?:\d+(?:[.,]\d+)*|(?<![\d.,])[.,]\d+)"
THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
THOUSAND = (
    r"(?:k|thousand|tusen|\u0442\u0438\u0441(?:\u044f\u0447(?:\u0430|\u0456)?)?)(?![^\W_])"
)
IN_THOUSANDS = re.compile(rf"\s*{THOUSAND}", re.IGNORECASE)
CURRENCIES = {"$": "usd", "€": "eur", "£": "gbp", "₴": "uah"}
UNIT_WORDS = {
    "ms": "ms millisecond milliseconds millisekund millisekunder мс мілісекунд",
    "s": "s sec secs second seconds sekund sekunder сек секунда секунди секунд",
    "min": "min mins minute minutes minut minuter хв хвилина хвилини хвилин",
    "h": "h hr hrs hour hours timme timmar год година години годин",
    "day": "day days dag dagar день дні днів",
    "kb": "kb kilobyte kilobytes кб кілобайт",
    "mb": "mb megabyte megabytes мб мегабайт",
    "gb": "gb gig gigs gigabyte gigabytes \u0433\u0431 гігабайт гігабайта гігабайти гігабайтів",
    "tb": "tb terabyte terabytes тб терабайт",
    "%": "% percent procent відсоток відсотки відсотків",
    "usd": "$ usd dollar dollars долар долари доларів",
    "eur": "€ eur euro euros євро",
    "gbp": "£ gbp pound pounds",
    "sek": "sek kr krona kronor",
    "uah": "₴ uah грн гривня гривні гривень",
}
UNITS = {word: unit for unit, words in UNIT_WORDS.items() for word in words.split()}
UNIT = "|".join(re.escape(word) for word in sorted(UNITS, key=len, reverse=True))
AMOUNT = re.compile(
    rf"(?:(?P<sign>[$€£₴])\s?)?(?P<number>{NUMBER}(?:[ \u00a0\u202f]?{THOUSAND}|(?!\d)))"
    rf"(?:[ \u00a0\u202f-]?(?P<unit>{UNIT})(?![^\W\d_]))?",
    re.IGNORECASE,
)
LIST_NUMBER = re.compile(r"^\s*(?:step\s+)?\d+[.):]\s", re.IGNORECASE)


@dataclass(frozen=True)
class Amount:
    text: str
    written: str
    number: str
    unit: str


def exact(number: str) -> str:
    digits = IN_THOUSANDS.sub("", number)
    plain = THOUSANDS.sub("", digits).replace(",", ".")
    if digits != number and plain.count(".") <= 1:
        return f"{Decimal(plain) * 1000:f}".removesuffix(".0")
    return f"0{plain}" if plain.startswith(".") else plain


def unit_of(found: re.Match[str]) -> str:
    return CURRENCIES.get(found["sign"] or "") or UNITS.get((found["unit"] or "").lower(), "")


def amounts(text: str) -> list[Amount]:
    return [
        Amount(
            text=found.group(),
            written=found["number"],
            number=exact(found["number"]),
            unit=unit_of(found),
        )
        for found in AMOUNT.finditer(text)
    ]


@lru_cache(maxsize=8)
def stated_units(source: str) -> dict[str, set[str]]:
    units: dict[str, set[str]] = {}
    for amount in amounts(source):
        units.setdefault(amount.number, set()).add(amount.unit)
    return units


def has_unit(source: str, amount: Amount) -> bool:
    return bool(amount.unit) and amount.unit in stated_units(source).get(amount.number, set())


def another_unit(source: str, amount: Amount) -> bool:
    units = stated_units(source).get(amount.number, set())
    return bool(amount.unit and units) and "" not in units and amount.unit not in units


def is_stated(source: str, amount: Amount) -> bool:
    held = amount.number in stated_units(source) or holds(source, amount.written)
    return held and not another_unit(source, amount)


def missing_amounts(source: str, text: str) -> list[str]:
    return [amount.text for amount in amounts(text) if not is_stated(source, amount)]


def holds_value(source: str, value: str) -> bool:
    if holds(source, value):
        return True
    found = amounts(value)
    if len(found) != 1 or found[0].text != value.strip():
        return False
    is_other_form = IN_THOUSANDS.search(value) and found[0].number in stated_units(source)
    return bool(is_other_form) or has_unit(source, found[0])


def unit_differs(source: str, fact: Fact) -> bool:
    given = amounts(f"{fact.value} {fact.unit}".strip())
    return any(another_unit(source, amount) for amount in given)


def figure_texts(spec: Spec) -> Iterator[tuple[str, list[str]]]:
    for insight in spec.insights:
        yield f"Insight {insight.point!r}", [insight.point, *insight.details]
    for step in spec.steps:
        yield f"Step {step.action!r}", [step.action]
    for example in spec.examples:
        yield f"Example {example.input!r}", [example.input, example.decision, example.result]
    for claim in spec.claims:
        yield f"Claim {claim.claim!r}", [claim.claim, claim.metric, claim.baseline]


def amount_findings(spec: Spec, source: str) -> list[str]:
    findings: list[str] = []
    for label, texts in figure_texts(spec):
        bare = [LIST_NUMBER.sub("", text) for text in texts]
        missing = [found for text in bare for found in missing_amounts(source, text)]
        if missing:
            listed = ", ".join(dict.fromkeys(missing))
            findings.append(f"{label} gives {listed}: the evidence does not hold it")
    return findings
