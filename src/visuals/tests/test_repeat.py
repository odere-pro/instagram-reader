import pytest

from kernel.models import Drawing, TierItem
from visuals.fakes import arrow, box
from visuals.repeat import better, repeats, tells

pytestmark = pytest.mark.req("RS-36")


def table(*rows: list[str], title: str = "Skills") -> Drawing:
    return Drawing(kind="table", title=title, rows=list(rows))


def flow(*names: str, title: str = "Map", detail: str = "") -> Drawing:
    boxes = [box(name) for name in names]
    boxes[0] = boxes[0].model_copy(update={"detail": detail})
    return Drawing(
        kind="diagram", title=title, boxes=boxes, arrows=[arrow(names[-2], names[-1])]
    )


def test_a_list_with_a_letter_behind_a_hand_is_the_same_list():
    whole = table(["Pruning"], ["Citations"], ["Harvest"])
    hidden = table(["Pruning"], ["Citation"], ["Harvest"])
    assert tells(whole, hidden)
    assert tells(hidden, whole)


def test_a_list_that_later_gets_a_second_column_is_told_by_the_full_table():
    first = table(["Pruning"], ["Grafting"])
    full = table(["Pruning", "Cut old wood"], ["Grafting", "Join two trees"])
    assert tells(full, first)
    assert not tells(first, full)


def test_a_diagram_that_slides_out_of_the_frame_is_told_by_the_whole_one():
    crash, report = "your app crashed", "bug report from a user"
    whole = flow("SOMETHING HAPPENS", crash, report, "AI agent", title="The trigger")
    cut = flow(
        "trigger", crash[1:], report[2:].replace("fr", ""), "AI agent", detail="SOMETHING HAPPENS"
    )
    assert tells(whole, cut)
    assert better(whole, cut)
    assert not better(cut, whole)


def test_a_flow_with_another_word_in_a_box_is_no_repeat():
    first = flow("bad agent", "pull requests", title="Bad agent, faster")
    later = flow("trigger", "agent", "pull request", title="Software factory")
    assert not repeats(later, first)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (table(["Build", "1 min"]), table(["Build", "10 min"])),
        (table(["Checkpoint 1"]), table(["Checkpoint 12"])),
        (table(["Model Oak"]), table(["Model Elm"])),
        (table(["C"], ["Rust"]), table(["C++"], ["Rust"])),
    ],
)
def test_other_numbers_and_other_names_are_no_repeat(first, second):
    assert not tells(second, first)
    assert not tells(first, second)


def test_a_tier_item_with_a_longer_name_is_another_item():
    def ranking(name: str) -> Drawing:
        tiers = [TierItem(tier="A", item=name, reason="")]
        return Drawing(kind="tier_list", title="Models", tiers=tiers)

    assert not tells(ranking("Elm 4 Flash Fast"), ranking("Elm 4 Flash"))


TREES = ("Elm", "Oak", "Ash", "Yew", "Fir", "Birch", "Maple", "Cedar", "Larch", "Beech", "Alder")


@pytest.mark.parametrize(
    ("full", "cut"),
    [
        (["Model A", "2500 dollars"], ["Model A", ""]),
        (["Model A", "15 GB"], ["Model A", "5 GB"]),
        (["Model A", "2.5 GB"], ["Model A", "5 GB"]),
        (["Model A", "2500 dollars"], ["Model A", "dollars"]),
        (["Gate", "✓"], ["Gate", "✗"]),
        (["Gate", "✓"], ["Gate", ""]),
    ],
)
def test_a_later_table_with_less_in_a_cell_does_not_replace_the_first(full, cut):
    rest = [[name, f"{name} dollars for {name}land"] for name in TREES]
    first, later = table(full, *rest), table(cut, *rest)
    assert not repeats(later, first)
    assert not tells(later, first)


def test_a_later_table_that_fills_an_empty_cell_replaces_the_first():
    first, later = table(["Model A", ""], ["Gate", "5"]), table(["Model A", "9"], ["Gate", "5"])
    assert repeats(later, first)


def test_a_table_with_marks_and_the_same_table_with_words_are_one_table():
    marks = table(["Gate", "✓", "❌"], ["Docs", "✗", "✔️"])
    words = table(["Gate", "yes", "no"], ["Docs", "No", "Yes"])
    assert repeats(words, marks)
