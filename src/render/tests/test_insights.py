import pytest

from kernel.models import Insight
from render.insights import insight_section

pytestmark = pytest.mark.req("RS-11")

TABLE = "| Tier | Items |\n|---|---|\n"


def section(*details: str, point: str = "Tools", kind: str = "comparison") -> str:
    fields = {"kind": kind, "point": point, "details": list(details), "source_tag": "[OCR f1]"}
    return insight_section([Insight.model_validate(fields)])


RANKED = [
    ("S+ tier: Gate", "S+"), ("Tier S: Gate", "S"), ("A+ tier: Gate", "A+"), ("S-Tier: Gate", "S"),
    ("tier-b : Gate", "B"), ("A-: Gate", "A-"), ("C: Gate", "C"), ("A+tier: Gate", "A+"),
]


@pytest.mark.parametrize(("detail", "tier"), RANKED)
def test_each_form_of_a_tier_makes_a_tier_table(detail, tier):
    text = section("F tier: Docs", detail)
    assert f"{TABLE}| **{tier}** | Gate |\n| **F** | Docs |" in text


@pytest.mark.parametrize("detail", ["Stage: Gate", "Best: Gate", "Tier: Gate", "G tier: Gate"])
def test_a_line_with_no_tier_letter_makes_no_tier_table(detail):
    assert TABLE not in section(detail, "S tier: Docs")


def test_the_tiers_with_a_sign_stand_in_the_order_of_the_ranks():
    text = section("A-: v", "B: w", "S: x", "A+: y", "S+: z", "A: u")
    tiers = [line.split("**")[1] for line in text.splitlines() if line.startswith("| **")]
    assert tiers == ["S+", "S", "A+", "A", "A-", "B"]


@pytest.mark.parametrize("kind", ["comparison", "warning"])
@pytest.mark.parametrize(
    "options",
    [("A: with the cache", "B: with no cache"), ("a: one", "b: two", "c: three")],
)
def test_options_with_a_letter_are_no_tier_table(kind, options):
    text = section(*options, kind=kind)
    assert TABLE not in text
    assert all(option in text for option in options)


@pytest.mark.parametrize(
    ("point", "details"),
    [
        ("Tier list of the tools", ("A: Gate", "B: Docs")),
        ("Ranking of the tools", ("A: Gate", "B: Docs")),
        ("Tools", ("A: Gate", "D: Docs")),
        ("Tools", ("B: Docs", "A: Gate")),
        ("Tools", ("S: Gate", "A: Docs")),
        ("Tools", ("A tier: Gate", "B: Docs")),
    ],
)
def test_bare_letters_of_a_ranking_are_a_tier_table(point, details):
    assert TABLE in section(*details, point=point)
