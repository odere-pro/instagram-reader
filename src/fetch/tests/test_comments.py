import pytest

from fetch.download import viewer_comments

pytestmark = pytest.mark.req("RS-03")


def kept(*texts: str) -> list[str]:
    return viewer_comments({"comments": [{"text": text, "author": "viewer"} for text in texts]})


@pytest.mark.parametrize(
    ("first", "second"),
    [("It needs 15 GB", "It needs 1.5 GB"), ("Use C", "Use C++"), ("Use C++", "Use C#")],
)
def test_two_comments_with_another_number_or_sign_both_stay(first, second) -> None:
    assert kept(first, second) == [first, second]


def test_a_repeat_with_other_marks_is_dropped() -> None:
    assert kept("It works", "it works!!", "\U0001f600") == ["It works"]
