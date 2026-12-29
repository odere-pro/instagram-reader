import pytest

from kernel.models import Evidence
from spec.fakes import ent, make_spec
from spec.ground import ground_spec
from spec.offers import call_words, offer_names

pytestmark = pytest.mark.req("RS-29")


@pytest.mark.parametrize(
    ("line", "name"),
    [
        ("Hämta min Sorvia Checklist högst upp på min sida.", "sorvia checklist"),
        ("Ladda ner vår nya Sorvia Guide idag.", "sorvia guide"),
        ("Här är mitt gratis Sorvia Nyhetsbrev.", "sorvia nyhetsbrev"),
        ("Забирай мій Sorvia Newsletter угорі на моїй сторінці.", "sorvia newsletter"),
        ("Отримай наш безкоштовний Sorvia Курс сьогодні.", "sorvia курс"),
        ("Запишись на мою Сорвія Розсилку.", "сорвія розсилку"),
    ],
)
def test_a_named_offer_of_a_swedish_or_ukrainian_author_is_found(line: str, name: str) -> None:
    assert offer_names(f"<evidence>\n[CAPTION] {line}\n</evidence>") == [name]


@pytest.mark.parametrize(
    "line",
    [
        "Jag körde den på min MacBook Pro",
        "Gå med i min kurs",
        "Sorvia Checklist från skolan börjar idag",
        "Я запустив це на моєму MacBook Pro",
        "Пройди мій курс",
    ],
)
def test_a_swedish_or_ukrainian_line_with_no_named_offer_gives_no_offer(line: str) -> None:
    assert offer_names(f"<evidence>\n[CAPTION] {line}\n</evidence>") == []


@pytest.mark.parametrize(
    "line",
    [
        "Skriv ordet PLANEN under videon.",
        "Kommentera PLANEN nedan.",
        "Skriv PLANEN i kommentarerna.",
        "Напиши слово PLANEN під цим відео.",
        "Напишіть PLANEN у коментарях.",
        "Залиш слово ПЛАН нижче.",
    ],
)
def test_a_swedish_or_ukrainian_call_word_is_found(line: str) -> None:
    word = "ПЛАН" if "ПЛАН" in line else "PLANEN"
    assert call_words(f"[ASR 00:01] {line}") == [word]


@pytest.mark.parametrize(
    "line",
    [
        "Skriv AI i sökfältet",
        "Skriv ordet hello under raden",
        "Напиши AI в пошуку",
        "Напиши слово hello під рядком",
    ],
)
def test_a_swedish_or_ukrainian_line_with_no_call_word_gives_none(line: str) -> None:
    assert call_words(f"[ASR 00:01] {line}") == []


@pytest.mark.parametrize(
    ("caption", "speech"),
    [
        ("Hämta min Sorvia Checklist högst upp på min sida.", "Skriv ordet PLANEN under videon."),
        ("Забирай мій Sorvia Checklist угорі на моїй сторінці.", "Напиши слово PLANEN під відео."),
    ],
)
def test_the_offer_of_a_swedish_or_ukrainian_author_is_dropped(caption: str, speech: str) -> None:
    evidence = Evidence(
        text=(
            "<evidence>\n"
            f"[CAPTION] Veltrix. {caption}\n"
            f"[ASR 00:01] Veltrix. {speech}\n"
            "[OCR f1] Veltrix\n"
            "</evidence>"
        ),
        tags=["[CAPTION]", "[ASR 00:01]", "[OCR f1]"],
    )
    veltrix = ent(type="organization", name="Veltrix", source_tag="[OCR f1]", confidence="high")
    offer = ent(type="product", name="Sorvia Checklist", source_tag="[CAPTION]", confidence="high")
    code = ent(type="concept", name="PLANEN", source_tag="[ASR 00:01]", confidence="low")
    spec = make_spec(entities=[veltrix, offer, code], claims=[], insights=[])
    grounded, notes = ground_spec(spec, evidence)
    assert [e.name for e in grounded.entities] == ["Veltrix"]
    assert "Dropped 2 items that name the offer of the author" in notes
