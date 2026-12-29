from typing import Any

import pytest

from evidence.pack import build_evidence
from evidence.promotion import is_promotion, without_promotion
from kernel.models import ReelInfo, Segment, Transcript

pytestmark = pytest.mark.req("RS-29")

SWEDISH_PROMOTION = [
    "Kommentera guide så skickar jag den.",
    "Skriv guide i kommentarerna.",
    "Följ mig för fler recept.",
    "Följ oss för mer.",
    "Följ @testkonto för fler tips.",
    "Länk i bio.",
    "Länken i profilen har alla steg.",
    "Prenumerera på kanalen.",
    "Dela detta med en vän.",
    "Skicka ett DM så får du listan.",
    "Länken i bion",
    "Länk i min bio",
    "Följ för mer",
    "Följ för fler tips",
]

UKRAINIAN_PROMOTION = [
    "Підпишись на сторінку.",
    "Підписуйтесь на канал.",
    "Напиши гайд в коментарях.",
    "Коментуй слово гайд.",
    "Посилання в біо.",
    "Пиши мені в директ.",
    "Я надішлю тобі список.",
    "Підписуйся на канал",
    "Підпишися на сторінку",
    "Посилання у профілі",
    "Посилання у біо",
    "Напиши гайд у коментарях",
    "Пиши мені у директ",
]

KEPT = [
    "Följ stegen i ordning.",
    "Prenumerationen kostar 99 kronor.",
    "Посилання між сервісами йде через чергу.",
    "Підписка коштує 10 доларів.",
    "Följ för varje steg listan ovan.",
    "Länken i biografin leder till källan.",
    "Сервіс підписує кожен запит.",
    "Посилання у таблиці веде до файлу.",
]


@pytest.mark.parametrize("sentence", SWEDISH_PROMOTION + UKRAINIAN_PROMOTION)
def test_promotion_forms_are_dropped(sentence: str) -> None:
    assert is_promotion(sentence, "")


@pytest.mark.parametrize("sentence", KEPT)
def test_content_forms_are_kept(sentence: str) -> None:
    assert not is_promotion(sentence, "")


def test_without_promotion_counts_each_sentence() -> None:
    text = "Följ stegen i ordning. Följ mig för mer. Підписка коштує 10 доларів. Підпишись зараз."
    kept, dropped = without_promotion(text, "")
    assert kept == "Följ stegen i ordning. Підписка коштує 10 доларів."
    assert dropped == 2


def test_build_evidence_counts_language_promotion() -> None:
    info_fields: dict[str, Any] = {
        "id": "abc",
        "url": "https://example.test/reel/abc",
        "caption": "Länk i bio. Ett enkelt recept.",
        "hashtags": [],
        "author_name": "",
        "author_handle": "",
        "upload_date": "20240101",
        "duration_s": 12.0,
        "comments": [],
    }
    transcript = Transcript(
        language="uk",
        segments=[Segment(start_s=0.0, end_s=3.0, text="Підпишись на канал. Мішаємо тісто.")],
    )
    evidence = build_evidence(ReelInfo(**info_fields), transcript, [], [])
    assert evidence.promotion_dropped == 2
    assert "Ett enkelt recept." in evidence.text
    assert "Мішаємо тісто." in evidence.text
    assert "Länk i bio" not in evidence.text
    assert "Підпишись" not in evidence.text
