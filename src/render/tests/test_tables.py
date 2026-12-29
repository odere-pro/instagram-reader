import pytest

from render.tables import code, safe

pytestmark = pytest.mark.req("RS-11")


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("git clone <repo>", "`git clone <repo>`"),
        ("a | b\nc", "`a \\| b c`"),
        ("echo `date`", "`` echo `date` ``"),
    ],
)
def test_a_command_shows_its_own_characters(text, shown):
    assert code(text) == shown


def test_text_stays_on_one_line_and_loads_no_image():
    assert safe("one\n```\ntwo <b> ![x](y)") == "one ``` two &lt;b&gt; !\\[x]\\(y)"


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("See [the docs](/LINK)", "See [the docs]\\(/LINK)"),
        ("[caption]: /PLANTED", "[caption]\\: /PLANTED"),
        ("[a][b]", "[a]\\[b]"),
        ("[OCR f1] and [ASR 00:01]", "[OCR f1] and [ASR 00:01]"),
    ],
)
def test_text_of_the_source_makes_no_link(text, shown):
    assert safe(text) == shown
