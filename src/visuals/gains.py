from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from itertools import permutations

from kernel.models import Claim, Drawing
from spec.amounts import amounts
from spec.match import holds
from visuals.groups import series


@dataclass(frozen=True)
class Gain:
    group: str
    high: tuple[str, Decimal]
    low: tuple[str, Decimal]

    @property
    def text(self) -> str:
        (name, value), (other, base) = self.high, self.low
        return f"{name!r} ({value}) with {other!r} ({base}) for {self.group}"


def _gains(drawings: list[Drawing], size: Decimal) -> list[Gain]:
    return [
        Gain(group, high, low)
        for drawing in drawings
        for group, values in series(drawing).items()
        for high, low in permutations(values, 2)
        if size > 0 and high[1] - low[1] == size
    ]


def _values(drawings: list[Drawing]) -> set[Decimal]:
    return {v for d in drawings for values in series(d).values() for _, v in values}


def _short_names(drawings: list[Drawing]) -> set[str]:
    groups = {group for drawing in drawings for group in series(drawing)}
    first = Counter(group.split()[0] for group in groups)
    return {name if first[name := group.split()[0]] == 1 else group for group in groups}


def _new_check(claim: Claim, gain: Gain, size: Decimal, drawings: list[Drawing]) -> str:
    told = " ".join((claim.claim, claim.baseline, claim.how_to_verify))
    own = claim.how_to_verify.strip().rstrip(".")
    if own and sum(holds(told, name) for name in _short_names(drawings)) > 1:
        return f"{own}. The gain {size} compares {gain.text}"
    return f"Compare {gain.text}: the difference is {size}"


def _wrong_gain(claim: Claim, drawings: list[Drawing]) -> tuple[Gain, Decimal] | None:
    text = " ".join((claim.claim, claim.metric, claim.baseline, claim.pass_threshold))
    given = [Decimal(a.number) for a in amounts(claim.pass_threshold) if a.number.count(".") < 2]
    for size in given:
        found = [] if size in _values(drawings) else _gains(drawings, size)
        named = [gain for gain in found if holds(text, gain.group)] or found
        if len(named) == 1:
            told = f"{text} {claim.how_to_verify}"
            is_told = all(holds(told, name) for name, _ in (named[0].high, named[0].low))
            return None if is_told else (named[0], size)
    return None


def explained_gains(
    claims: list[Claim], drawings: list[Drawing]
) -> tuple[list[Claim], list[str]]:
    made: list[Claim] = []
    findings: list[str] = []
    for claim in claims:
        wrong = _wrong_gain(claim, drawings)
        if wrong is not None:
            gain, size = wrong
            findings.append(
                f"Changed how to verify the claim {claim.claim!r}: "
                f"the gain {size} compares {gain.text}"
            )
            how = _new_check(claim, gain, size, drawings)
            claim = claim.model_copy(update={"how_to_verify": how})
        made.append(claim)
    return made, findings
