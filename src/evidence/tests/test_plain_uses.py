import pytest

from evidence.pack import useful_comments
from evidence.promotion import call_word, without_promotion

pytestmark = pytest.mark.req("RS-07")


@pytest.mark.parametrize(
    "text",
    [
        "Comment out or delete line 5.",
        "Comment out the old call, and run it again.",
        "Create a topic and subscribe three workers.",
        "Open the queue and subscribe 2 workers.",
        "Create a topic and subscribe each worker.",
        "Comment code to explain the why, not the what.",
        "Comment functions for the next reader.",
        "Comment code and tests with care.",
        "Comment code to help the next developer get the idea.",
        "Comment functions and get cleaner diffs.",
        "Comment code for the reader and close the issue.",
        "Follow for the next steps in the list.",
        "Kommentera koden så att andra förstår den.",
        "Коментуй код, щоб інші його розуміли.",
        "Follow for each step the list above.",
        "The diet I follow for more energy: eggs and rice.",
        "3 rules to follow for daily practice.",
    ],
)
def test_a_code_or_a_queue_instruction_is_no_call(text) -> None:
    assert without_promotion(text, "") == (text, 0)


@pytest.mark.parametrize(
    "text",
    [
        "Comment KIT and I will send it.",
        "Comment below or share it.",
        "Like and subscribe.",
        "Please subscribe for more.",
        "Follow me and subscribe!",
        "Follow for more AI tips.",
        "Follow for part 2.",
        "Comment kit and I will send it.",
        "Comment kit to get the guide.",
        "Comment kit for the link.",
        "Comment yes if you want it.",
        "Comment kit, and we'll send the file.",
        "Follow for the next part.",
        "Make sure to follow for more.",
        "Comment pasta to get the recipe.",
        "Comment guide below",
        "Comment link for the details.",
        "Comment link to get the code.",
        "Comment plan and you will get it.",
        "Kommentera kit och vi skickar guiden.",
        "Kommentera guide för guiden.",
        "Коментуй гайд, щоб забрати файл.",
        "Kommentera guide så skickar jag den.",
        "Kommentera KIT.",
        "Kommentera nedan.",
        "Коментуй гайд, щоб отримати список.",
        "Коментуй слово гайд.",
    ],
)
def test_a_call_of_the_author_still_goes(text) -> None:
    assert without_promotion(text, "") == ("", 1)


def test_two_comments_with_another_number_both_stay() -> None:
    comments = ["It needs 15 GB", "It needs 1.5 GB", "Use C", "Use C++", "use c++!"]
    assert useful_comments(comments, "") == comments[:4]


def test_a_topic_word_after_comment_is_no_call_word() -> None:
    assert call_word("Comment code to explain the why.") == ""
    assert call_word("Comment kit and I will send it.") == "kit"
    assert call_word("Comment pasta to get the recipe.") == "pasta"


def test_a_price_before_a_call_in_one_sentence_stays() -> None:
    assert without_promotion("Orbix costs 9 dollars follow me for more", "") == (
        "Orbix costs 9 dollars",
        1,
    )
