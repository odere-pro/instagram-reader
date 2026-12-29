import re

import pytest

from kernel.tiers import TIER_NAME
from render import insights
from visuals import check

pytestmark = pytest.mark.req("RS-11")

NAME = re.compile(TIER_NAME, re.IGNORECASE)


@pytest.mark.parametrize("text", ["S", "S+", "S+ tier", "Tier S", "A+ tier", "b-tier", "TIER-C"])
def test_each_form_of_a_tier_name_is_a_tier(text):
    assert NAME.fullmatch(text)


@pytest.mark.parametrize("text", ["G", "SS", "tier", "Step A1", ""])
def test_a_text_that_is_no_tier_name_is_no_tier(text):
    assert not NAME.fullmatch(text)


def test_the_table_rule_and_the_drawing_rule_read_one_pattern():
    assert insights.RANK.pattern == check.RANK.pattern
    assert TIER_NAME in insights.RANK.pattern
    assert insights.TIER_NAME is TIER_NAME
    assert check.TIER_NAME is TIER_NAME
