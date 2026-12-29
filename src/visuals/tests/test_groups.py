import pytest

from kernel.models import Drawing, Evidence
from spec.fakes import clm
from visuals.check import checked
from visuals.gains import explained_gains
from visuals.groups import aligned, series

pytestmark = pytest.mark.req("RS-36")

SHIFTED = [
    ["Oak 5", "Plain", "61.5", ""],
    ["", "Pruned", "70.0", ""],
    ["", "Pruned twice", "74.5", ""],
    ["", "Elm Fast", "Plain", "68.0"],
    ["", "", "Pruned", "72.0"],
    ["", "", "Pruned twice", "75.0"],
    ["", "Oak total gain", "+13.0", ""],
    ["", "Elm total gain", "+7.0", ""],
]
ALIGNED = [
    ["Oak 5", "Plain", "61.5"],
    ["", "Pruned", "70.0"],
    ["", "Pruned twice", "74.5"],
    ["Elm Fast", "Plain", "68.0"],
    ["", "Pruned", "72.0"],
    ["", "Pruned twice", "75.0"],
    ["Oak total gain", "+13.0", ""],
    ["Elm total gain", "+7.0", ""],
]


def test_a_group_that_starts_one_column_late_moves_back() -> None:
    assert aligned(SHIFTED) == ALIGNED


@pytest.mark.parametrize(
    "rows",
    [
        ALIGNED,
        [],
        [["", "a"], ["b", "c"]],
        [["a", "b", "c", ""], ["", "d", "e", "f"]],
        [["", "Mon", "Tue"], ["Ada", "x", ""], ["Bo", "", "x"]],
        [["Oak", "1", "2"], ["Elm", "3", "4"]],
        [["a", "b", "", ""], ["", "c", "", ""], ["", "", "", "d"]],
    ],
)
def test_any_other_table_stays_as_it_is(rows: list[list[str]]) -> None:
    assert aligned(rows) == rows


HEADED = [
    ["Oak 5", "", ""],
    ["Plain", "61.5", ""],
    ["Pruned", "70.0", ""],
    ["Elm Fast", "", ""],
    ["Plain", "68.0", ""],
]


def test_a_group_name_on_its_own_row_goes_next_to_its_values() -> None:
    assert aligned(HEADED) == [
        ["Oak 5", "Plain", "61.5"],
        ["", "Pruned", "70.0"],
        ["Elm Fast", "Plain", "68.0"],
    ]


@pytest.mark.parametrize(
    "rows",
    [
        HEADED[:3],
        HEADED[1:],
        [*HEADED, ["Ash", "", ""]],
        [["Oak 5", ""], ["Plain", "tall"], ["Elm", ""], ["Plain", "small"]],
        [["Oak 5", "", ""], ["Plain", "1", "2"], ["Elm", "", ""], ["Plain", "3", "4"]],
        [["Watering"], ["Pruning"]],
    ],
    ids=["one group", "no first group", "empty group", "words", "two values", "a list"],
)
def test_rows_that_are_no_groups_of_numbers_stay(rows: list[list[str]]) -> None:
    assert aligned(rows) == rows


def chart(rows: list[list[str]] = ALIGNED) -> Drawing:
    return Drawing(kind="chart", title="Tree bench", rows=rows)


def test_a_series_holds_the_values_of_each_group() -> None:
    made = series(chart())
    assert [(name, [label for label, _ in rows]) for name, rows in made.items()] == [
        ("Oak 5", ["Plain", "Pruned", "Pruned twice"]),
        ("Elm Fast", ["Plain", "Pruned", "Pruned twice"]),
    ]


def claim(**fields):
    base = {
        "claim": "Pruned gives a large gain",
        "metric": "gain",
        "baseline": "Plain",
        "pass_threshold": "+13.0 for Oak 5",
        "how_to_verify": "Compare Plain with Pruned",
        "source_tag": "[OCR f1]",
    }
    return clm(**{**base, **fields})


def test_a_gain_names_the_two_rows_that_give_it() -> None:
    made, findings = explained_gains([claim()], [chart()])
    assert made[0].how_to_verify == (
        "Compare 'Pruned twice' (74.5) with 'Plain' (61.5) for Oak 5: the difference is 13.0"
    )
    assert made[0].claim == "Pruned gives a large gain"
    assert len(findings) == 1 and "'Pruned twice'" in findings[0]


BOTH = "Compare the total gain of Oak 5 and Elm on the tree bench"


@pytest.mark.parametrize("end", ["", "."])
def test_a_claim_about_two_groups_keeps_its_own_check(end: str) -> None:
    given = claim(claim="Oak 5 gains more than Elm", baseline="Elm gain", how_to_verify=BOTH + end)
    made, findings = explained_gains([given], [chart()])
    assert made[0].how_to_verify == (
        f"{BOTH}. The gain 13.0 compares 'Pruned twice' (74.5) with 'Plain' (61.5) for Oak 5"
    )
    assert len(findings) == 1


def test_two_groups_with_one_first_word_need_their_full_names() -> None:
    rows = [["Oak 5", *ALIGNED[0][1:]], *ALIGNED[1:3], ["Oak 6", *ALIGNED[3][1:]], *ALIGNED[4:6]]
    made, _ = explained_gains([claim()], [chart(rows)])
    assert made[0].how_to_verify.startswith("Compare 'Pruned twice' (74.5)")


@pytest.mark.parametrize(
    "fields",
    [
        {"pass_threshold": ""},
        {"pass_threshold": "+99"},
        {"pass_threshold": "74.5"},
        {"how_to_verify": "Compare Pruned twice with Plain"},
        {"pass_threshold": "+4.5"},
    ],
    ids=["none", "no pair", "a value", "right rows", "right pair of the claim"],
)
def test_a_claim_with_no_wrong_gain_stays_as_it_is(fields: dict[str, str]) -> None:
    if fields == {"pass_threshold": "+4.5"}:
        fields = {**fields, "claim": "Pruned twice beats Pruned"}
    given = [claim(**fields)]
    assert explained_gains(given, [chart()]) == (given, [])


def test_a_gain_that_two_groups_give_stays_as_it_is() -> None:
    rows = [["A", "Plain", "1"], ["", "Pruned", "3"], ["B", "Plain", "5"], ["", "Pruned", "7"]]
    given = [claim(pass_threshold="+2", claim="It is better", how_to_verify="Test it")]
    assert explained_gains(given, [chart(rows)]) == (given, [])


def test_no_table_changes_no_claim() -> None:
    assert explained_gains([claim()], []) == ([claim()], [])


def test_the_drawing_of_a_grouped_chart_has_three_columns() -> None:
    lines = [f"[OCR f1] {' | '.join(cell for cell in row if cell)}" for row in ALIGNED]
    evidence = Evidence(text="\n".join(lines), tags=["[OCR f1]"])
    made, _ = checked(chart(SHIFTED), evidence)
    assert made is not None and made.rows == ALIGNED
