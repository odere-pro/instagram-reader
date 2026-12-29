import pytest

from kernel.models import DataItem, Evidence, Insight
from spec.fakes import ent, make_spec, term
from spec.ground import ground_spec
from spec.offers import call_words, offer_names

pytestmark = pytest.mark.req("RS-10")

OFFER = Evidence(
    text=(
        "<evidence>\n"
        "[CAPTION] Veltrix confirms a new plant. "
        "Grab my Tindra Masterclass at the top of my page.\n"
        "[ASR 00:01] Veltrix said that the plant opens in Osterlund.\n"
        "[OCR f1] Veltrix update\n"
        "[OCR f3] Free Tindra Masterclass today\n"
        "</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:01]", "[OCR f1]", "[OCR f3]"],
)


def test_a_named_course_of_the_author_is_an_offer():
    assert offer_names(OFFER.text) == ["tindra masterclass"]


@pytest.mark.parametrize(
    "line",
    [
        "I ran it on my MacBook Pro",
        "Over the course of a week it got faster",
        "Join my course",
        "The Tindra Masterclass of the school starts today",
        "This is our step-by-step guide",
    ],
)
def test_a_line_with_no_named_offer_of_the_author_gives_no_offer(line):
    assert offer_names(f"<evidence>\n[CAPTION] {line}\n</evidence>") == []


def test_an_offer_with_free_before_the_name_is_found():
    text = "[ASR 00:01] Download our free Novaleaf Checklist now"
    assert offer_names(text) == ["novaleaf checklist"]


def test_each_item_that_names_the_offer_is_dropped_with_one_note():
    spec = make_spec(
        entities=[
            ent(type="organization", name="Veltrix", source_tag="[OCR f1]", confidence="high"),
            ent(type="product", name="Tindra Masterclass", source_tag="[OCR f3]", confidence="low"),
        ],
        terms=[term("Tindra Masterclass", tag="[OCR f3]")],
        insights=[
            Insight(
                kind="other",
                point="Plant",
                details=["Veltrix opens a plant", "Free Tindra Masterclass today"],
                source_tag="[CAPTION]",
            ),
            Insight(kind="other", point="Tindra Masterclass", details=[], source_tag="[OCR f3]"),
        ],
        claims=[],
        research_questions=["What does the Tindra Masterclass teach?", "Where is the plant?"],
        data_to_collect=[
            DataItem(what="Plant size", why="verify", where_to_get="Veltrix", priority="P1"),
            DataItem(
                what="Price", why="verify", where_to_get="Tindra  masterclass page", priority="P2"
            ),
        ],
    )
    grounded, notes = ground_spec(spec, OFFER)
    assert [e.name for e in grounded.entities] == ["Veltrix"]
    assert grounded.terms == []
    assert [i.point for i in grounded.insights] == ["Plant"]
    assert grounded.insights[0].details == ["Veltrix opens a plant"]
    assert grounded.research_questions == ["Where is the plant?"]
    assert [d.what for d in grounded.data_to_collect] == ["Plant size"]
    assert "tindra masterclass" not in grounded.model_dump_json().lower()
    assert "Dropped 6 items that name the offer of the author" in notes


def test_a_spec_stays_whole_when_the_evidence_holds_no_offer():
    text = "<evidence>\n[CAPTION] Veltrix update\n</evidence>"
    evidence = Evidence(text=text, tags=["[CAPTION]"])
    veltrix = ent(type="organization", name="Veltrix", source_tag="[CAPTION]", confidence="high")
    spec = make_spec(entities=[veltrix], claims=[], insights=[])
    grounded, notes = ground_spec(spec, evidence)
    assert [e.name for e in grounded.entities] == ["Veltrix"]
    assert not any("offer" in note for note in notes)


CALL = Evidence(
    text=(
        "<evidence>\n"
        "[CAPTION] Veltrix confirms a new plant in Osterlund.\n"
        "[ASR 00:01] Veltrix said that the plant opens. Type the word LISTAN under this video.\n"
        "</evidence>"
    ),
    tags=["[CAPTION]", "[ASR 00:01]"],
)


def test_a_call_word_of_the_author_is_found():
    assert call_words(CALL.text) == ["LISTAN"]
    assert call_words("[ASR 00:01] Comment 'PLAN' below and I send it") == ["PLAN"]


@pytest.mark.parametrize(
    "line",
    [
        "Type AI in the search bar",
        "Write the word hello under the line",
        "The comment API below the fold",
    ],
)
def test_a_line_with_no_call_word_gives_none(line):
    assert call_words(f"[ASR 00:01] {line}") == []


def test_each_item_with_the_call_word_is_dropped_and_the_same_word_in_small_letters_stays():
    veltrix = ent(type="organization", name="Veltrix", source_tag="[CAPTION]", confidence="high")
    code = ent(type="concept", name="LISTAN", source_tag="[ASR 00:01]", confidence="low")
    spec = make_spec(
        entities=[veltrix, code],
        claims=[],
        insights=[],
        research_questions=["What does LISTAN give?", "Is the listan plant open?"],
    )
    grounded, notes = ground_spec(spec, CALL)
    assert [e.name for e in grounded.entities] == ["Veltrix"]
    assert grounded.research_questions == ["Is the listan plant open?"]
    assert "Dropped 2 items that name the offer of the author" in notes


@pytest.mark.parametrize(
    "lines",
    [
        "[CAPTION] Type RAG in the comments and I send it.\n[ASR 00:01] RAG finds a text first.",
        "[CAPTION] A pan.\n[COMMENT 1] Drop RAG below for the link.",
        "[CAPTION] A pan.\n[COMMENT 1] Comment OCR below",
    ],
)
def test_the_topic_and_a_word_of_a_viewer_are_no_call_word(lines: str) -> None:
    assert call_words(f"<evidence>\n{lines}\n</evidence>") == []


def test_a_frame_note_of_the_card_does_not_make_the_call_word_a_topic() -> None:
    lines = "[CAPTION] Type KIT below and I send it.\n[FRAME f9] The card says KIT."
    assert call_words(lines) == ["KIT"]


def test_a_call_word_in_a_source_tag_drops_no_item() -> None:
    evidence = Evidence(
        text="<evidence>\n[CAPTION] Type OCR below and I send it.\n[OCR f1] Veltrix\n</evidence>",
        tags=["[CAPTION]", "[OCR f1]"],
    )
    veltrix = ent(type="organization", name="Veltrix", source_tag="[OCR f1]", confidence="high")
    grounded, notes = ground_spec(
        make_spec(entities=[veltrix], claims=[], insights=[]), evidence
    )
    assert [e.name for e in grounded.entities] == ["Veltrix"]
    assert not any("offer" in note for note in notes)
