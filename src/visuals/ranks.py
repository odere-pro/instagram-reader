import re
from decimal import Decimal
from itertools import permutations

from kernel.models import Drawing
from visuals.groups import series, short_names

INSIDE = r"(?:[^.!?\n]|\.(?=\S))*?"
WINS = r"(?:outperform(?:s|ed|ing)?|beats?|surpass(?:es|ed|ing)?|(?:is|are) better than)"
DENIED = re.compile(r"\b(?:not|never|cannot|no longer|fails? to)\b|n['\u2019]t\b", re.IGNORECASE)
Row = tuple[str, Decimal]


def _says(text: str, winner: str, loser: str) -> bool:
    found = re.search(
        rf"(?<!\w){re.escape(winner)}(?!\w)({INSIDE})\b{WINS}\b(?!\s+by\b){INSIDE}"
        rf"(?<!\w){re.escape(loser)}(?!\w)",
        text,
        re.IGNORECASE,
    )
    return found is not None and not DENIED.search(found[1])


def says_winner(text: str, winners: tuple[str, str], losers: tuple[str, str]) -> bool:
    return any(_says(text, one, two) for one in set(winners) for two in set(losers))


def _across(winner: list[Row], loser: list[Row]) -> str:
    pairs = [
        f"{name!r} ({value}) against {other!r} ({base})"
        for name, value in winner
        for other, base in loser
        if value > base
    ]
    return f"only between different rows: {'; '.join(pairs)}" if pairs else "in no pair of rows"


def _lower_winners(text: str, drawing: Drawing) -> dict[tuple[str, str], str]:
    groups = series(drawing)
    names = short_names([drawing])
    found: dict[tuple[str, str], str] = {}
    for winner, loser in permutations(groups, 2):
        base = dict(groups[loser])
        shared = [(value, base[name]) for name, value in groups[winner] if name in base]
        is_lower = bool(shared) and all(value < other for value, other in shared)
        if is_lower and says_winner(text, (winner, names[winner]), (loser, names[loser])):
            found[winner, loser] = (
                f"Check {text!r}: {loser} has the higher value in each of the {len(shared)} rows "
                f"of the chart. {winner} is higher {_across(groups[winner], groups[loser])}"
            )
    return found


def rank_findings(texts: list[str], drawings: list[Drawing]) -> list[str]:
    found: dict[tuple[str, str], str] = {}
    for drawing in drawings:
        for text in texts:
            found = {**_lower_winners(text, drawing), **found}
    return list(found.values())
