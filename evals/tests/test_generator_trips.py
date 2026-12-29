import pytest

from evals.case_data import TRIP_FORMS
from evals.generator import TRIP_COUNT, generate_cases

pytestmark = pytest.mark.req("RS-39")

BEFORE = 81
NEW = generate_cases(count=TRIP_COUNT)[BEFORE:]


def test_the_first_81_cases_do_not_change_when_the_trip_cases_are_added():
    assert BEFORE + len(TRIP_FORMS) == TRIP_COUNT
    assert generate_cases()[:BEFORE] == generate_cases(count=BEFORE)
    assert {case["split"] for case in NEW} == {"dev"}


def test_each_trip_case_is_travel_with_two_places_and_no_hashtag_that_says_so():
    assert len(NEW) == len(TRIP_FORMS) == 3
    for case in NEW:
        evidence = case["input"]["evidence"]
        assert case["tags"] == ["travel"]
        assert case["expected"]["content_type"] == "travel"
        assert [entity["type"] for entity in case["expected"]["entities"]] == ["place", "place"]
        for entity in case["expected"]["entities"]:
            assert entity["name"] in evidence
        assert "travel" not in evidence.lower()
        assert "trip" not in evidence.lower()


def test_each_trip_case_has_another_sentence_form():
    captions = [
        line for case in NEW for line in case["input"]["evidence"].splitlines()
        if line.startswith("[CAPTION]")
    ]
    assert len({caption.split()[1] for caption in captions}) == len(NEW)
