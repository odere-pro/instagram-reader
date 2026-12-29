
import pytest

from kernel.models import (
    Evidence,
    Insight,
)
from spec.extract import extract_spec
from spec.fakes import (
    EVIDENCE,
    FakeProvider,
    ent,
    make_spec,
)
from spec.ground import check_spec, ground_insights, ground_spec

pytestmark = pytest.mark.req("RS-10")

TIERS = Evidence(
    text=(
        "<evidence>\n[ASR 00:01] Zento two small, C tier. Velo four one flash, B tier\n"
        "[OCR f1] Zento 2\n[OCR f1] Small\n[OCR f2] Velo\n[OCR f2] Legend\n"
        "[OCR f3] 4.1 | Flash\n[OCR f4] Kavo3.8\n[OCR f4] Legend\n[OCR f4] 27B\n"
        "[FRAME f3] A tier list. B: Velo V4.1 Flash C: Zento 2 Small\n</evidence>"
    ),
    tags=["[ASR 00:01]", "[OCR f1]", "[OCR f2]", "[OCR f3]", "[OCR f4]", "[FRAME f3]"],
)


def ranking(details):
    spec = make_spec(
        insights=[
            Insight(kind="mapping", point="Ranking", details=details, source_tag="[FRAME f3]")
        ],
        entities=[],
        claims=[],
    )
    grounded, notes = ground_spec(spec, TIERS)
    return grounded.insights[0].details, notes


def test_a_ranking_row_stays_when_the_evidence_holds_each_part_of_it():
    rows = [
        "Zento 2 Small is C tier",
        "Zento 2 Small: C tier",
        "Zento 2 Small (C tier)",
        "C tier - Zento 2 Small",
    ]
    details, notes = ranking(rows)
    assert details == rows
    assert notes == []


def test_a_ranking_row_stays_with_a_finding_when_the_evidence_holds_only_its_words():
    rows = ["Zento 2 Small is C tier", "Velo 4.1 Flash is B tier", "Kavo 3.8 27B B tier"]
    details, notes = ranking(rows)
    assert details == rows
    assert notes == [
        "Check 2 of 3 items of the insight 'Ranking': the evidence holds each word of an item, "
        "not the whole text: 'Velo 4.1 Flash is B tier'; 'Kavo 3.8 27B B tier'"
    ]


def test_a_name_that_the_screen_writes_with_no_space_before_its_number_stays():
    details, notes = ranking(["Kavo 3.8 27B B tier"])
    assert details == ["Kavo 3.8 27B B tier"]
    assert len(notes) == 1


def test_a_ranking_row_with_a_word_that_the_evidence_lacks_is_dropped():
    rows = ["Ghost 2 Small is C tier", "Zento 9 Small is C tier", "Zent 2 Small is C tier"]
    details, notes = ranking(rows)
    assert details == []
    assert notes == [
        f"Dropped {row!r} from insight 'Ranking': the evidence does not hold it" for row in rows
    ]


def test_a_row_of_link_words_only_is_dropped():
    details, notes = ranking(["is a", "Zento 2 Small is C tier"])
    assert details == ["Zento 2 Small is C tier"]
    assert notes == ["Dropped 'is a' from insight 'Ranking': the evidence does not hold it"]


NAMES = Evidence(
    text=(
        "<evidence>\n[OCR f1] Kavo3.8\n[OCR f1] 27B\n"
        "[FRAME f1] A tier list. S: Zeta-5.3 Flash B: Velo V4.1 Flash Fast, Kavo3.8 27B\n"
        "</evidence>"
    ),
    tags=["[OCR f1]", "[FRAME f1]"],
)


def entity_findings(names):
    spec = make_spec(
        entities=[
            ent(type="product", name=name, source_tag="[FRAME f1]", confidence="med")
            for name in names
        ],
        claims=[],
    )
    return [finding for finding in check_spec(spec, NAMES) if finding.startswith("Entity ")]


def test_an_entity_that_the_evidence_writes_with_other_spaces_or_marks_is_no_finding():
    assert entity_findings(["Kavo 3.8 27B", "Zeta 5.3 Flash", "Kavo3.8"]) == []


def test_an_entity_with_each_word_in_the_evidence_gets_a_softer_finding():
    assert entity_findings(["Velo 4.1 Flash Fast"]) == [
        "Entity 'Velo 4.1 Flash Fast' is not in the evidence text as written: "
        "the evidence holds each word of it"
    ]


def test_an_entity_with_a_word_that_the_evidence_lacks_is_still_a_finding():
    assert entity_findings(["Ghost 7 Ultra", "Kavo 9.9 27B"]) == [
        "Entity 'Ghost 7 Ultra' is not in the evidence text",
        "Entity 'Kavo 9.9 27B' is not in the evidence text",
    ]


def test_prompt_lists_a_presenter_as_an_entity_also_when_it_is_the_author():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    assert "A person who speaks or presents in the Reel is an entity" in prompt
    assert "also when that person is the author" in prompt


def test_prompt_bars_two_groups_in_one_insight_and_a_person_as_a_concept():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    prompt = provider.calls[0][0]
    assert "Never put two groups in one insight" in prompt
    assert "A person, an organization or a place is never a concept" in prompt
    after = prompt.split("</evidence>")[-1]
    assert "one insight for each group" in after
    assert "and the author too when the [AUTHOR] line gives a name" in after
    assert "A handle that starts with @ is no name" in after
    assert "an offer of the author" in after and "is no entity" in after


def handle_pack(author: str) -> Evidence:
    text = f"<evidence>\n[AUTHOR] {author}\n[OCR f1] Lena Ashby and Nike\n</evidence>"
    return Evidence(text=text, tags=["[AUTHOR]", "[OCR f1]"])


def named(entities: list[tuple[str, str]], pack: Evidence) -> tuple[list[str], list[str]]:
    listed = [
        ent(name=name, type="person", confidence="high", source_tag=tag) for name, tag in entities
    ]
    grounded, notes = ground_spec(make_spec(entities=listed, claims=[]), pack)
    return [entity.name for entity in grounded.entities], notes


def test_an_entity_that_is_only_the_handle_of_the_author_is_dropped():
    entities = [("@clipdesk", "[AUTHOR]"), ("Clipdesk", "[AUTHOR]"), ("Lena Ashby", "[OCR f1]")]
    names, notes = named(entities, handle_pack("@clipdesk"))
    assert names == ["Lena Ashby"]
    assert not any("clipdesk" in note.lower() for note in notes)


def test_the_name_of_the_author_stays_and_the_handle_next_to_it_is_dropped():
    entities = [("Nike", "[AUTHOR]"), ("@nike", "[AUTHOR]"), ("Lena Ashby", "[OCR f1]")]
    names, _ = named(entities, handle_pack("Nike (@nike)"))
    assert names == ["Nike", "Lena Ashby"]


def test_a_handle_in_another_line_is_no_author_handle():
    pack = Evidence(
        text="<evidence>\n[AUTHOR] @clipdesk\n[OCR f1] thanks @nike\n</evidence>",
        tags=["[AUTHOR]", "[OCR f1]"],
    )
    names, _ = named([("@nike", "[OCR f1]")], pack)
    assert names == ["@nike"]


@pytest.mark.req("RS-11")
def test_a_field_name_that_the_model_writes_as_an_item_is_removed() -> None:
    kept, _ = ground_insights(
        [
            Insight(
                kind="steps",
                point="Sizes",
                details=["Start with one", "source_tag: ASR 00:09, ASR 00:12"],
                source_tag="[ASR 00:09]",
            )
        ],
        "Start with one",
    )
    assert kept[0].details == ["Start with one"]
