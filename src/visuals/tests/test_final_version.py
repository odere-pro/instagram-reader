from pathlib import Path

import pytest

from kernel.models import Drawing, Insight
from visuals.check import checked, shows, without_rankings
from visuals.draw import draw_visuals
from visuals.fakes import EVIDENCE, FakeProvider, tier_list
from visuals.repeat import continues, joined, part_of, replaces, tells

pytestmark = pytest.mark.req("RS-36")

FRAMES = [Path(f"frame_{number}.jpg") for number in range(1, 10)]


def table(*rows, title="Models", kind="table", columns=()) -> Drawing:
    made = [list(row) for row in rows]
    return Drawing(kind=kind, title=title, rows=made, columns=list(columns))


def kept(drawing: Drawing) -> Drawing:
    made, _ = checked(drawing, EVIDENCE)
    assert made
    return made


CARD = table(("Price", "9 dollars"), ("Speed", "40 tokens"), ("Memory", "8 GB"))
LATER = table(("Price", "20 dollars"), ("Speed", "90 tokens"), ("Context", "32 k"))


def test_the_last_version_of_a_table_replaces_the_first_one() -> None:
    texts = {3: "Price 9 dollars Speed 40 tokens Memory 8 GB", 9: "Price 20 dollars Speed 90"}
    texts[9] += " tokens Context 32 k"
    provider = FakeProvider([made.model_dump_json() for made in (CARD, LATER)])
    visuals, findings = draw_visuals(FRAMES, texts, EVIDENCE, provider)
    shown = [(v.frame, v.drawing.rows) for v in visuals if v.drawing]
    assert (len(visuals), shown) == (1, [(9, LATER.rows)])
    assert any("last version" in finding for finding in findings)


def test_one_changed_cell_of_a_scrolling_table_takes_the_last_value() -> None:
    first = table(("Qwen", "9 GB"), ("Phi", "3 GB"), ("Gemma", "4 GB"), ("Llama", "8 GB"))
    later = table(("Phi", "3 GB"), ("Gemma", "5 GB"), ("Llama", "8 GB"), ("Mistral", "7 GB"))
    assert continues(first, later)
    assert joined(first, later).rows == [["Qwen", "9 GB"], *later.rows]


@pytest.mark.parametrize("title", ["", "Plans"])
def test_two_tables_with_other_columns_are_two_tables(title: str) -> None:
    one = (("Price", "$20"), ("Speed", "fast"), ("Context", "200k"))
    two = (("Price", "$10"), ("Speed", "slow"), ("Context", "1M"))
    first = table(*one, title=title, columns=("Feature", "Claude"))
    later = table(*two, title=title, columns=("Feature", "Gemini"))
    assert not replaces(later, first) and not continues(first, later)


def test_two_tables_with_no_title_and_no_columns_are_two_tables() -> None:
    first = table(("Price", "$20"), ("Speed", "fast"), title="")
    later = table(("Price", "$10"), ("Speed", "slow"), title="")
    assert not replaces(later, first) and not continues(first, later)


def test_a_later_part_of_a_table_updates_its_rows_and_keeps_the_rest() -> None:
    first = table(("Rent", "900"), ("Food", "300"), ("Fun", "50"), ("Gym", "30"), ("Car", "90"))
    later = table(("Rent", "950"), ("Food", "350"))
    assert continues(first, later) and not replaces(later, first)
    assert joined(first, later).rows == [*later.rows, *first.rows[2:]]


def test_one_changed_cell_with_no_new_row_takes_the_last_value() -> None:
    first = table(("Rent", "900"), ("Food", "300"), ("Fun", "50"))
    later = table(("Rent", "900"), ("Food", "350"), ("Fun", "50"))
    assert continues(first, later)
    assert joined(first, later).rows == later.rows


def test_rows_with_one_name_stay_apart() -> None:
    fruit = [("Fruit", "Apple"), ("Fruit", "Banana")]
    grain = [("Grain", "Oats"), ("Grain", "Rice")]
    nuts = [("Nuts", "Almond"), ("Nuts", "Walnut")]
    first, later = table(*fruit, *grain), table(*grain, *nuts)
    assert joined(first, later).rows == [list(row) for row in (*fruit, *grain, *nuts)]


def test_a_cut_or_empty_cell_never_replaces_a_whole_one() -> None:
    first = table(("Phi", "very small"), ("Gemma", "4 GB"), ("Llama", "8 GB"))
    later = table(("Phi", "very sma"), ("Gemma", ""), ("Llama", "8 GB"), ("Mistral", "7 GB"))
    assert joined(first, later).rows == [*first.rows, ["Mistral", "7 GB"]]


@pytest.mark.parametrize(
    ("first", "second"), [("Go", "Django"), ("secure", "insecure"), ("active", "inactive")]
)
def test_two_names_with_another_meaning_are_two_names(first: str, second: str) -> None:
    rows = (("Rust", "x"), ("Python", "y"))
    assert not tells(table((second, "z"), *rows), table((first, "z"), *rows))


def test_a_chart_with_its_numbers_in_the_first_column_is_a_table() -> None:
    chart = table(("5 dollars", "Model B"), ("1 min", "Build"), kind="chart")
    assert kept(chart).rows == chart.rows


def test_a_chart_of_years_with_no_values_stays_a_picture() -> None:
    chart = table(("2024", ""), ("2025", ""), kind="chart")
    assert kept(chart).kind == "picture"


def advice(*details: str, point="Which one to pick") -> Insight:
    return Insight(kind="comparison", point=point, details=list(details), source_tag="[CAPTION]")


def test_options_that_name_the_ranked_items_are_no_ranking() -> None:
    ranking = tier_list(("S", "Orbix", ""), ("A", "Zento", ""))
    options = advice("A: Orbix when you need offline use", "B: Zento when you need speed")
    assert without_rankings([options], [ranking]) == ([options], [])


def test_a_ranking_that_starts_at_a_is_still_a_repeat() -> None:
    ranking = tier_list(("A", "Orbix", ""), ("B", "Zento", ""))
    assert without_rankings([advice("A: Orbix", "B: Zento")], [ranking])[0] == []


def test_a_reason_with_a_number_that_the_speech_says_in_words_stays() -> None:
    spoken = EVIDENCE.model_copy(
        update={
            "text": "<evidence>\n[LANG] en\n[ASR 00:05] Model B costs five dollars.\n"
            "[OCR f3] Model B\n</evidence>"
        }
    )
    for amount, reason in (("5", "costs 5 dollars"), ("7", "")):
        ranking = tier_list(("B", "Model B", f"costs {amount} dollars"))
        made, findings = checked(ranking, spoken)
        assert made and made.tiers[0].reason == reason
        assert bool(findings) is (amount == "7")


def test_a_table_with_yes_and_no_for_marks_is_shown_by_its_frame() -> None:
    made = table(("Offline", "yes", "no"), ("Export", "no", "yes"), ("Sharing", "yes", "yes"))
    assert shows(made, "Orbix | Zento\nOffline\nExport\nSharing")
    assert not shows(made, "Another page of text")
    assert not shows(table(("yes", "no"), ("no", "yes")), "Another page")


FULL = tier_list(
    ("S", "Alder 5 Pro", ""), ("A", "Birch 2 Mini", ""), ("A", "Hazel 3", ""), ("B", "Cedar", ""),
    ("C", "Linden 2 Small", ""),
)


@pytest.mark.parametrize(
    ("early", "is_part"),
    [
        ((("S", "Alder 5 Pro"), ("A", "Birch"), ("B", "Ceda"), ("C", "Linde")), True),
        ((("S", "Alder 5 Pro"), ("B", "Birch"), ("A", "Ceda"), ("S", "Linde")), False),
        ((("S", "Alder 5 Pro"), ("A", "Bi"), ("B", "Ce")), False),
        ((("S", "Maple"), ("A", "Willow"), ("B", "Ceda")), False),
        ((), False),
    ],
    ids=["cut names", "other tiers", "two letters", "other items", "empty"],
)
def test_an_early_ranking_with_cut_names_is_a_part_of_the_full_one(early, is_part) -> None:
    assert part_of(FULL, tier_list(*((tier, item, "") for tier, item in early))) is is_part


def test_a_first_row_that_repeats_the_column_names_is_no_row() -> None:
    rows = [("area", "finds"), ("Gate", "acid"), ("Model A", "flow"), ("Model B", "sun")]
    made = kept(table(*rows, columns=("Area", "Finds")))
    assert (made.columns, made.rows) == (["Area", "Finds"], [list(row) for row in rows[1:]])


def test_a_table_with_no_column_names_keeps_its_first_row() -> None:
    rows = [("Gate", "acid"), ("Model A", "flow"), ("Model B", "sun")]
    assert kept(table(*rows)).rows == [list(row) for row in rows]
