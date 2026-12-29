import pytest

from kernel.models import Evidence, Link
from spec.fakes import BARE, make_spec, step
from spec.ground import ground_spec

pytestmark = pytest.mark.req("RS-10")

NOTE = (
    "The diagram WATERING LOOP contains three boxes: Soak -> Drain -> Dry "
    "An arrow from Dry leads back to Soak with the text: Repeat each week."
)
BACK = ("Dry", "Soak", "Repeat each week")


def link(start: str, end: str, label: str = "") -> Link:
    return Link(start=start, end=end, label=label, source_tag="[FRAME f2]")


def grounded(*notes: str, links: list[tuple[str, ...]], tag: str = "FRAME", **fields):
    lines = [f"[{tag} f{n}] {note}" for n, note in enumerate(notes, 2)]
    tags = [f"[{tag} f{n}]" for n, _ in enumerate(notes, 2)]
    evidence = Evidence(text="\n".join(["<evidence>", *lines, "</evidence>"]), tags=tags)
    spec = make_spec(**{**BARE, "links": [link(*one) for one in links], **fields})
    made, remarks = ground_spec(spec, evidence)
    return made.links, [remark for remark in remarks if remark.startswith("Added")]


def shown(links: list[Link]) -> list[tuple[str, str, str]]:
    return [(one.start, one.end, one.label) for one in links]


@pytest.mark.parametrize(
    "note",
    [
        NOTE,
        NOTE.replace("three boxes:", "3 boxes in a sequence:"),
        NOTE.replace("->", "\u2192"),
    ],
)
def test_the_arrows_of_counted_boxes_that_the_model_left_out_come_back(note: str) -> None:
    links, remarks = grounded(note, links=[BACK])
    assert shown(links) == [("Soak", "Drain", ""), ("Drain", "Dry", ""), BACK]
    assert {one.source_tag for one in links} == {"[FRAME f2]"}
    assert remarks == [
        "Added the arrows of 'Soak' -> 'Drain' -> 'Dry' from a frame note: check the frame"
    ]


def test_only_the_missing_arrow_is_added_with_the_spelling_of_the_model() -> None:
    links, _ = grounded(NOTE, links=[("soak", "drain", "slowly"), BACK])
    assert shown(links) == [("drain", "Dry", ""), ("soak", "drain", "slowly"), BACK]


def test_two_notes_with_one_chain_add_it_once() -> None:
    links, remarks = grounded(NOTE, NOTE, links=[BACK])
    assert len(links) == 3 and len(remarks) == 1


def test_the_name_of_a_stage_ends_the_chain_too() -> None:
    links, _ = grounded(NOTE, links=[], flow=[step("Dry", "[FRAME f2]")])
    assert shown(links) == [("Soak", "Drain", ""), ("Drain", "Dry", "")]


@pytest.mark.parametrize(
    "note",
    [
        NOTE.replace("three boxes", "the flow"),
        NOTE.replace("three", "two"),
        NOTE.replace("three", "four"),
        NOTE.replace("-> Dry", "-> Air"),
        NOTE.replace("Drain", "Drain. The next box says: Wait"),
        NOTE.replace("Drain", "one two three four five six seven"),
        NOTE.replace("-> Drain ->", "-> ->"),
        NOTE.replace("->", "and"),
    ],
    ids=[
        "no count",
        "more boxes than the count",
        "fewer boxes than the count",
        "unknown last box",
        "two texts in a box",
        "long text",
        "empty box",
        "no arrow",
    ],
)
def test_an_unclear_chain_adds_no_arrow(note: str) -> None:
    links, remarks = grounded(note, links=[BACK])
    assert (shown(links), remarks) == ([BACK], [])


def test_a_label_between_two_boxes_is_no_box() -> None:
    note = "Diagram: Soak -> weekly -> Dry Dry -> by hand -> Soak"
    links, remarks = grounded(note, links=[BACK])
    assert (shown(links), remarks) == ([BACK], [])


def test_a_screen_line_adds_no_arrow() -> None:
    links, remarks = grounded(NOTE, links=[BACK], tag="OCR")
    assert (shown(links), remarks) == ([BACK], [])


def test_a_spec_with_no_flow_and_no_link_gets_no_arrow() -> None:
    assert grounded(NOTE, links=[]) == ([], [])
