import pytest

from fetch.reel import BadReel, reel_id, reel_url

pytestmark = pytest.mark.req("RS-18")

ID = "CxAmPlE_1-2"
CANONICAL = f"https://www.instagram.com/reel/{ID}/"


@pytest.mark.parametrize(
    "value",
    [
        ID,
        f"  {ID}\n",
        CANONICAL,
        f"https://www.instagram.com/reel/{ID}",
        f"https://www.instagram.com/reel/{ID}/?share=x1&y=2",
        f"https://www.instagram.com/reel/{ID}?share=x1",
        f"https://www.instagram.com/reel/{ID}/#top",
        f"http://instagram.com/reel/{ID}/",
        f"https://m.instagram.com/reel/{ID}/",
        f"instagram.com/reel/{ID}/",
        f"www.instagram.com/reel/{ID}/",
        f"https://www.instagram.com/reels/{ID}/",
        f"https://www.instagram.com/p/{ID}/",
        f"https://www.instagram.com/tv/{ID}/",
        f"https://www.instagram.com/some.user_1/reel/{ID}/",
        f"HTTPS://WWW.INSTAGRAM.COM/reel/{ID}/",
    ],
)
def test_each_valid_form_gives_the_id_and_the_plain_link(value: str) -> None:
    assert reel_id(value) == ID
    assert reel_url(value) == CANONICAL


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "abc",
        "bad!",
        "two words",
        "https://www.instagram.com/",
        "https://www.instagram.com/some.user_1/",
        f"https://example.com/reel/{ID}/",
        f"https://www.instagram.com.example.com/reel/{ID}/",
        f"https://notinstagram.com/reel/{ID}/",
        f"https://www.instagram.com/stories/{ID}/",
        "https://www.instagram.com/reel/ab/",
        "A" * 65,
        f"https://www.instagram.com/reel/{'A' * 65}/",
        f"https://www.instagram.com/reel/{ID}/extra/path",
    ],
)
def test_any_other_value_is_refused_with_both_valid_forms(value: str) -> None:
    with pytest.raises(BadReel) as caught:
        reel_url(value)
    message = str(caught.value)
    assert "Not a Reel ID or URL" in message
    assert "https://www.instagram.com/reel/" in message
    assert value.strip()[:20] in message


def test_a_share_link_is_refused_with_its_own_hint() -> None:
    with pytest.raises(BadReel) as caught:
        reel_id("https://www.instagram.com/share/reel/BAbcdEFgh1")
    assert "share link" in str(caught.value)


def test_bad_reel_is_a_value_error() -> None:
    assert issubclass(BadReel, ValueError)


def test_an_id_that_starts_with_a_dash_is_valid() -> None:
    assert reel_id("-xAmPlE_1-2") == "-xAmPlE_1-2"
    assert reel_url("-xAmPlE_1-2") == "https://www.instagram.com/reel/-xAmPlE_1-2/"
