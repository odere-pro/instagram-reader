import pytest

from kernel.models import Claim, Drawing
from spec.fakes import clm
from visuals.marks import settled_marks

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


def claim(**fields) -> Claim:
    base = {
        "claim": "Oak 5 outperforms Elm when it is Pruned.",
        "metric": "total gain",
        "baseline": "Elm total gain",
        "pass_threshold": "+13.0 pts",
        "how_to_verify": "Compare the total gains",
        "source_tag": "[OCR f1]",
    }
    return clm(**{**base, **fields})


def test_a_gain_of_the_winner_becomes_a_comparison_with_the_loser() -> None:
    made, findings = settled_marks([claim()], [chart()])
    assert made == [
        claim(
            metric="Tree bench",
            baseline="Elm Fast, 'Plain': 68.0",
            pass_threshold="more than 68.0",
            how_to_verify=(
                "Compare Oak 5, 'Pruned' (70.0) with Elm Fast, 'Plain' (68.0). "
                "In the row 'Pruned', Elm Fast has 72.0"
            ),
        )
    ]
    assert findings == [
        "Changed the pass mark of the claim 'Oak 5 outperforms Elm when it is Pruned.': "
        "the gain 13.0 shows how much Oak 5 improved, not that it is higher than Elm Fast"
    ]


def test_a_claim_that_names_no_row_takes_the_row_of_the_gain() -> None:
    made, _ = settled_marks([claim(claim="Oak 5 beats Elm Fast")], [chart()])
    assert made[0].how_to_verify.startswith("Compare Oak 5, 'Pruned twice' (74.5) with")


def test_the_longest_row_name_in_the_claim_counts() -> None:
    made, _ = settled_marks([claim(claim="Pruned twice, Oak 5 beats Elm")], [chart()])
    assert "'Pruned twice' (74.5)" in made[0].how_to_verify


def test_a_row_that_the_loser_does_not_have_gives_no_second_sentence() -> None:
    made, _ = settled_marks([claim()], [chart(ROWS[:4])])
    assert made[0].how_to_verify == "Compare Oak 5, 'Pruned' (70.0) with Elm Fast, 'Plain' (68.0)"


def test_a_chart_with_no_title_keeps_the_metric() -> None:
    drawing = chart().model_copy(update={"title": " "})
    made, _ = settled_marks([claim()], [drawing])
    assert made[0].metric == "total gain"


@pytest.mark.parametrize(
    "fields",
    [
        {"claim": "Oak 5 gains more than Elm"},
        {"claim": "Oak 5 does not outperform Elm"},
        {"claim": "Oak 5 gains 13.0 points when it is Pruned twice"},
        {"claim": "Oak 5 beats Ash"},
        {"pass_threshold": ""},
        {"pass_threshold": "+99"},
        {"pass_threshold": "more than 68.0"},
        {"pass_threshold": "+7.0"},
    ],
    ids=[
        "a gain claim",
        "denied",
        "one group",
        "unknown loser",
        "no mark",
        "no gain",
        "a value",
        "the gain of the loser",
    ],
)
def test_any_other_claim_stays_as_it_is(fields: dict[str, str]) -> None:
    given = [claim(**fields)]
    assert settled_marks(given, [chart()]) == (given, [])


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [*ROWS[:3], ["Elm Fast", "Wild", "68.0"]],
        [["Oak 5", "Bare", "57.0"], ["", "Plain", "61.5"], *ROWS[1:]],
    ],
    ids=["no chart", "no start row", "two gains"],
)
def test_a_chart_that_gives_no_sure_start_row_changes_no_claim(rows: list[list[str]]) -> None:
    assert settled_marks([claim()], [chart(rows)]) == ([claim()], [])
