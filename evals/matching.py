from collections.abc import Callable, Hashable, Sequence
from typing import TypeVar

Wanted = TypeVar("Wanted", bound=Hashable)
Given = TypeVar("Given")


def pairs_of[Wanted: Hashable, Given](
    wanted: Sequence[Wanted], given: Sequence[Given], fits: Callable[[Wanted, Given], bool]
) -> dict[int, int]:
    holder: dict[int, int] = {}

    def place(want: int, seen: set[int]) -> bool:
        for number, item in enumerate(given):
            if number in seen or not fits(wanted[want], item):
                continue
            seen.add(number)
            if number not in holder or place(holder[number], seen):
                holder[number] = want
                return True
        return False

    for want in range(len(wanted)):
        place(want, set())
    return {want: number for number, want in holder.items()}


def best_pairs(worth: Sequence[Sequence[int]]) -> dict[int, int]:
    best: dict[frozenset[int], tuple[int, dict[int, int]]] = {frozenset(): (0, {})}
    for want, row in enumerate(worth):
        for used, (total, pairs) in list(best.items()):
            for number, gain in enumerate(row):
                taken = used | {number}
                if gain and number not in used and total + gain > best.get(taken, (0, {}))[0]:
                    best[taken] = (total + gain, {**pairs, want: number})
    return max(best.values(), key=lambda found: found[0])[1]


def unmatched[Wanted: Hashable, Given](
    wanted: Sequence[Wanted], given: Sequence[Given], fits: Callable[[Wanted, Given], bool]
) -> list[Wanted]:
    pairs = pairs_of(wanted, given, fits)
    return [want for number, want in enumerate(wanted) if number not in pairs]
