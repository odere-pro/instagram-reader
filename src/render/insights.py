import re

from kernel.models import Insight
from kernel.tiers import TIER_NAME
from render.tables import LINE_BREAK, bold, cell, opening, safe, table

GROUP_KINDS = ("mapping", "comparison")
RANK = re.compile(rf"^\s*{TIER_NAME}\s*:\s*(.*)$", re.IGNORECASE)
RANK_ORDER = "SABCDEF"
SIGNS = "+ -"
OPTION = re.compile(r"^\s*[ABCDEF]\s*:", re.IGNORECASE)
RANKING = re.compile(r"\b(?:tier|rank)", re.IGNORECASE)
MIN_RANKS = 2
STEP_NUMBER = re.compile(r"^\s*\d+[.)]\s+")


def _are_options(insight: Insight) -> bool:
    letters = "".join(detail.strip()[:1].upper() for detail in insight.details)
    bare = all(OPTION.match(detail) for detail in insight.details)
    return bare and RANK_ORDER[1:].startswith(letters) and not RANKING.search(insight.point)


def _place(tier: str) -> tuple[int, int]:
    return RANK_ORDER.index(tier[0]), SIGNS.index(tier[1:] or " ")


def _ranks(insight: Insight) -> list[tuple[str, str]]:
    found = [RANK.match(detail) for detail in insight.details]
    ranks = [(f"{match[1].upper()}{match[2]}", match[3]) for match in found if match]
    if len(ranks) < MIN_RANKS or len(ranks) < len(insight.details) or _are_options(insight):
        return []
    return sorted(ranks, key=lambda rank: _place(rank[0]))


def _tiers(insight: Insight) -> str:
    rows = [[bold(tier), cell(items)] for tier, items in _ranks(insight)]
    return f"{bold(insight.point)} {safe(insight.source_tag)}\n\n{table(['Tier', 'Items'], rows)}"


def _groups(insights: list[Insight]) -> str:
    rows = [
        [bold(i.point), LINE_BREAK.join(cell(detail) for detail in i.details), cell(i.source_tag)]
        for i in insights
    ]
    return table(["Group", "Items", "Source"], rows)


def _bullet(insight: Insight) -> str:
    head = f"- **{safe(insight.point)}** ({insight.kind}) {safe(insight.source_tag)}"
    if insight.kind == "steps":
        details = [
            f"  {number}. {opening(STEP_NUMBER.sub('', detail))}"
            for number, detail in enumerate(insight.details, 1)
        ]
    else:
        details = [f"  - {opening(detail)}" for detail in insight.details]
    return "\n".join([head, *details])


def insight_section(insights: list[Insight]) -> str:
    ranked = [i for i in insights if _ranks(i)]
    grouped = [i for i in insights if i.kind in GROUP_KINDS and i.details and i not in ranked]
    rest = [i for i in insights if i not in ranked and i not in grouped]
    blocks = [
        *(_tiers(insight) for insight in ranked),
        _groups(grouped) if grouped else "",
        "\n".join(_bullet(insight) for insight in rest),
    ]
    return "\n\n".join(block for block in blocks if block) or "- none"
