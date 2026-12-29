import pytest

from kernel.models import Drawing
from visuals.ranks import rank_findings

pytestmark = pytest.mark.req("RS-36")

ROWS = [
    ["Oak 5", "Plain", "61.5"],
    ["", "Pruned", "70.0"],
    ["", "Pruned twice", "74.5"],
    ["Elm Fast", "Plain", "68.0"],
    ["", "Pruned", "72.0"],
    ["", "Pruned twice", "75.0"],
]


def chart(rows: list[list[str]] = ROWS) -> Drawing:
    return Drawing(kind="chart", title="Tree bench", rows=rows)


@pytest.mark.parametrize(
    "text",
    [
        "Oak 5 outperforms Elm when a gardener prunes it.",
        "Pruning allows trees like Oak 5 to outperform Elm Fast",
        "Oak 5 beats Elm",
        "Oak 5 is better than Elm",
    ],
)
def test_a_winner_that_is_lower_in_each_row_gets_both_comparisons(text: str) -> None:
    findings = rank_findings([text], [chart()])
    assert findings == [
        f"Check {text!r}: Elm Fast has the higher value in each of the 3 rows of the chart. "
        "Oak 5 is higher only between different rows: 'Pruned' (70.0) against 'Plain' (68.0); "
        "'Pruned twice' (74.5) against 'Plain' (68.0); "
        "'Pruned twice' (74.5) against 'Pruned' (72.0)"
    ]


def test_a_winner_that_is_never_higher_says_so() -> None:
    rows = [["Oak", "Plain", "1"], ["", "Pruned", "2"], ["Elm", "Plain", "3"], ["", "Pruned", "4"]]
    findings = rank_findings(["Oak beats Elm"], [chart(rows)])
    assert findings == [
        "Check 'Oak beats Elm': Elm has the higher value in each of the 2 rows of the chart. "
        "Oak is higher in no pair of rows"
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Elm outperforms Oak 5",
        "Oak 5 is outperformed by Elm",
        "Oak 5 does not outperform Elm",
        "Oak 5 never beats Elm",
        "Oak 5 gains more than Elm",
        "Oak 5 grows. A hedge beats Elm",
        "Oak 5 beats Ash",
        "",
    ],
)
def test_a_text_that_the_chart_does_not_question_gets_no_finding(text: str) -> None:
    assert rank_findings([text], [chart()]) == []


@pytest.mark.parametrize(
    "rows",
    [
        [*ROWS[:2], ["", "Pruned twice", "76.0"], *ROWS[3:]],
        [*ROWS[:3], ["Elm Fast", "Wild", "99.0"]],
        [["Oak 5", "61.5"], ["Elm", "68.0"]],
        [],
    ],
    ids=["one row higher", "no shared row", "no groups", "no rows"],
)
def test_a_chart_that_does_not_decide_gives_no_finding(rows: list[list[str]]) -> None:
    assert rank_findings(["Oak 5 beats Elm"], [chart(rows)]) == []


def test_two_texts_with_one_comparison_get_one_finding() -> None:
    findings = rank_findings(["Oak 5 beats Elm", "Pruned, Oak 5 outperforms Elm"], [chart()])
    assert len(findings) == 1 and "'Oak 5 beats Elm'" in findings[0]
