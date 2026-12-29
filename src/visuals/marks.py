from decimal import Decimal
from itertools import permutations

from kernel.models import Claim, Drawing
from spec.match import holds
from visuals.gains import Gain, gains_of, given_sizes
from visuals.groups import Series, series, short_names
from visuals.ranks import says_winner


def _row_of(claim: Claim, gain: Gain, values: dict[str, Decimal]) -> str:
    named = [row for row in values if row != gain.low[0] and holds(claim.claim, row, whole=True)]
    return max(named, key=len, default=gain.high[0])


def _compared(claim: Claim, gain: Gain, loser: str, groups: Series, title: str) -> Claim:
    start = gain.low[0]
    own, other = dict(groups[gain.group]), dict(groups[loser])
    row = _row_of(claim, gain, own)
    check = (
        f"Compare {gain.group}, {row!r} ({own[row]}) with {loser}, {start!r} ({other[start]})"
    )
    if row in other:
        check += f". In the row {row!r}, {loser} has {other[row]}"
    return claim.model_copy(
        update={
            "metric": title.strip() or claim.metric,
            "baseline": f"{loser}, {start!r}: {other[start]}",
            "pass_threshold": f"more than {other[start]}",
            "how_to_verify": check,
        }
    )


def _settled(claim: Claim, drawing: Drawing) -> tuple[Claim, str]:
    groups = series(drawing)
    names = short_names([drawing])
    for size in given_sizes(claim, [drawing]):
        gains = gains_of([drawing], size)
        for winner, loser in permutations(groups, 2):
            own = [gain for gain in gains if gain.group == winner]
            if len(own) != 1 or own[0].low[0] not in dict(groups[loser]):
                continue
            if says_winner(claim.claim, (winner, names[winner]), (loser, names[loser])):
                note = (
                    f"Changed the pass mark of the claim {claim.claim!r}: the gain {size} shows "
                    f"how much {winner} improved, not that it is higher than {loser}"
                )
                return _compared(claim, own[0], loser, groups, drawing.title), note
    return claim, ""


def settled_marks(claims: list[Claim], drawings: list[Drawing]) -> tuple[list[Claim], list[str]]:
    made: list[Claim] = []
    findings: list[str] = []
    for claim in claims:
        for drawing in drawings:
            claim, note = _settled(claim, drawing)
            if note:
                findings.append(note)
                break
        made.append(claim)
    return made, findings
