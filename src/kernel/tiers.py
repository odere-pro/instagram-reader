import re
from collections.abc import Sequence

TIER_NAME = r"(?:TIER[ -]?)?([SABCDEF])((?:\+|-(?!TIER))?)(?:[ -]?TIER)?"
OPTION = re.compile(r"^\s*[ABCDEF]\s*:", re.IGNORECASE)
RANKING = re.compile(r"\b(?:tier|rank)", re.IGNORECASE)
OPTION_ORDER = "ABCDEF"


def are_options(point: str, details: Sequence[str]) -> bool:
    letters = "".join(detail.strip()[:1].upper() for detail in details)
    bare = all(OPTION.match(detail) for detail in details)
    return bare and OPTION_ORDER.startswith(letters) and not RANKING.search(point)
