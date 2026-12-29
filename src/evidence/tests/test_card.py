import pytest

from evidence.pack import card_test
from kernel.models import Transcript

pytestmark = pytest.mark.req("RS-36")

SILENT = Transcript(language="en", segments=[])


@pytest.mark.parametrize(
    "text", ["Comment KIT or tap the link in my profile", "Comment OATHto join the", "Subscribe"]
)
def test_a_call_of_the_author_is_a_card(text):
    assert card_test("", SILENT)(text)


@pytest.mark.parametrize("text", ["Policy Gate", "comment lines in code", "A comment by a user"])
def test_content_is_no_card(text):
    assert not card_test("", SILENT)(text)
