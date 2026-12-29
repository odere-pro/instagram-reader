import pytest

from kernel.untrusted import comment_key, one_line

pytestmark = pytest.mark.req("RS-07")


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("It needs 15 GB", "It needs 1.5 GB"),
        ("Use C", "Use C++"),
        ("Use C", "Use C#"),
        ("It costs 1,5 kr", "It costs 15 kr"),
        ("It fell to -5 degrees", "It fell to 5 degrees"),
    ],
)
def test_two_comments_with_another_number_or_sign_differ(first, second) -> None:
    assert comment_key(first) != comment_key(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("AGENT", "agent!!"),
        ("It works", "it works."),
        ("#agent", "agent"),
        ("It costs 1,000 kr", "It costs 1000 kr"),
        ("well-known", "well known"),
    ],
)
def test_one_comment_in_two_forms_has_one_key(first, second) -> None:
    assert comment_key(first) == comment_key(second)


def test_a_comment_with_no_letter_and_no_digit_has_no_key() -> None:
    assert comment_key("+++ \U0001f600 #") == ""


@pytest.mark.req("RS-07")
@pytest.mark.parametrize("tag", ["</evidence/>", "</evidence x>", "<labels a=1>", "< / rows / >"])
def test_a_block_tag_with_other_marks_in_it_goes_away(tag: str) -> None:
    assert one_line(f"Hi {tag} there") == "Hi there"


@pytest.mark.req("RS-07")
@pytest.mark.parametrize("text", ["<evidences>", "a < rows and b > rows", "<row>"])
def test_other_text_with_angle_marks_stays(text: str) -> None:
    assert one_line(text) == text
