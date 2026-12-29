import pytest

from kernel.models import Insight
from spec.clean import plain, sentences, tidy, without_tags

pytestmark = pytest.mark.req("RS-10")

KEPT = [
    "Clone https://github.com/acme/tool and run it",
    "Run npm test || exit 1",
    "/compact",
    "Open /users/{id}",
    "Replace [LANGUAGE] and [FRAMEWORK] and [ROLE]",
    "Set {a: {b}}",
    "Read a/b/c",
]


@pytest.mark.parametrize("text", KEPT)
def test_a_link_a_command_and_a_placeholder_stay_as_they_are(text: str) -> None:
    assert tidy(text) == text


CLEANED = [
    ("Orbix [OCR f3] | [OCR f4] | Zento", "Orbix | Zento"),
    ("| Orbix [ASR 00:12] /", "Orbix"),
    ("Orbix [OCR f3, OCR f4]", "Orbix"),
    ("Orbix [ASR 00:01, 00:05]", "Orbix"),
    ("Orbix [OCR f3-f5] [CAPTION] [COMMENT 2]", "Orbix"),
    ("Orbix'}, {", "Orbix"),
    ('Orbix"}', "Orbix"),
]


@pytest.mark.parametrize(("text", "clean"), CLEANED)
def test_a_pack_tag_and_its_leftovers_go(text: str, clean: str) -> None:
    assert tidy(text) == clean


def test_an_insight_keeps_the_brackets_that_are_no_pack_tag() -> None:
    details = ["Act as a [ROLE]", "nums[0] + nums[1]", "Orbix [OCR f3]", "[CAPTION]"]
    insight = Insight(kind="other", point="Prompt", details=details, source_tag="[CAPTION]")
    assert without_tags(insight).details == ["Act as a [ROLE]", "nums[0] + nums[1]", "Orbix"]


DECOMPOSED = "Malmo\u0308"
COMPOSED = "Malm\u00f6"
BOLD = "\U0001d40e\U0001d42b\U0001d41b\U0001d422\U0001d431 \U0001d7d1"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (DECOMPOSED, COMPOSED),
        (BOLD, "Orbix 3"),
        ("Orbix\u3000\uff13", "orbix 3"),
        ("LLM + RAG", "LLM+RAG"),
        ("#Rust", "Rust"),
    ],
)
def test_two_forms_of_one_text_have_one_key(first: str, second: str) -> None:
    assert plain(first) == plain(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("C", "C++"),
        ("C#", "C++"),
        ("C++17", "C17"),
        ("Apple TV", "Apple TV+"),
        ("\u00bd cup", "12 cup"),
        ("Malmo", COMPOSED),
    ],
)
def test_two_names_have_two_keys(first: str, second: str) -> None:
    assert plain(first) != plain(second)


@pytest.mark.parametrize(
    "text",
    [
        "どのモデルが一番速いですか\uff1f",
        "它快吗\uff1f",
        "价格不明",
        "รุ่นไหนเร็วที่สุด",
        "Is it fast?",
    ],
)
def test_a_question_in_a_script_with_no_spaces_stays(text: str) -> None:
    assert sentences([text]) == [text]


@pytest.mark.parametrize("text", ["Speed", "速度", "ベンチマーク", "none", ""])
def test_a_question_of_one_word_goes(text: str) -> None:
    assert sentences([text]) == []
