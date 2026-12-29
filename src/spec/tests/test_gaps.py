import pytest

from kernel.models import DataItem
from spec.extract import extract_spec
from spec.fakes import EVIDENCE, FakeProvider, make_spec

pytestmark = pytest.mark.req("RS-10")

DATA = [DataItem(what="Speed test", why="verify", where_to_get="maker site", priority="P1")]


def test_an_empty_data_list_gets_one_more_call_that_fills_only_that_list():
    first = make_spec(data_to_collect=[])
    second = make_spec(one_line_summary="Another text", entities=[], data_to_collect=DATA)
    provider = FakeProvider([first.model_dump_json(), second.model_dump_json()])
    spec = extract_spec(EVIDENCE, provider)
    assert len(provider.calls) == 2
    assert spec == make_spec(data_to_collect=DATA)


def test_the_second_call_names_each_empty_list():
    first = make_spec(research_questions=[], data_to_collect=[])
    provider = FakeProvider([first.model_dump_json(), make_spec().model_dump_json()])
    spec = extract_spec(EVIDENCE, provider)
    note = provider.calls[1][0].split("</evidence>")[-1]
    assert "research_questions and data_to_collect" in note
    assert "failed the schema" not in note
    assert spec.research_questions == ["Is it fast?"]
    assert spec.data_to_collect == DATA


def test_a_bad_answer_to_the_second_call_gets_one_more_call():
    first = make_spec(data_to_collect=[])
    provider = FakeProvider(
        [first.model_dump_json(), "not json", make_spec(data_to_collect=DATA).model_dump_json()]
    )
    assert extract_spec(EVIDENCE, provider) == make_spec(data_to_collect=DATA)
    assert len(provider.calls) == 3


def test_a_second_answer_that_leaves_a_list_empty_gets_one_more_call_for_that_list():
    first = make_spec(research_questions=[], data_to_collect=[])
    second = make_spec(research_questions=["Is it fast?"], data_to_collect=[])
    provider = FakeProvider(
        [first.model_dump_json(), second.model_dump_json(), make_spec().model_dump_json()]
    )
    spec = extract_spec(EVIDENCE, provider)
    note = provider.calls[2][0].split("</evidence>")[-1]
    assert "left data_to_collect empty" in note
    assert spec == make_spec()


def test_two_bad_answers_to_the_fill_calls_keep_the_first_answer():
    first = make_spec(data_to_collect=[])
    provider = FakeProvider([first.model_dump_json(), "not json", "not json"])
    assert extract_spec(EVIDENCE, provider) == first
    assert len(provider.calls) == 3


def test_a_spec_with_no_entity_and_no_claim_gets_no_second_call():
    sparse = make_spec(entities=[], claims=[], research_questions=[], data_to_collect=[])
    provider = FakeProvider([sparse.model_dump_json()])
    assert extract_spec(EVIDENCE, provider) == sparse
    assert len(provider.calls) == 1


def test_a_full_spec_gets_no_second_call():
    provider = FakeProvider([make_spec().model_dump_json()])
    extract_spec(EVIDENCE, provider)
    assert len(provider.calls) == 1


def test_an_empty_summary_gets_one_more_call_that_fills_only_the_summary():
    first = make_spec(one_line_summary="")
    second = make_spec(one_line_summary="The widget is fast", entities=[])
    provider = FakeProvider([first.model_dump_json(), second.model_dump_json()])
    spec = extract_spec(EVIDENCE, provider)
    note = provider.calls[1][0].rsplit("\n\n", 1)[-1]
    assert len(provider.calls) == 2
    assert "left one_line_summary empty" in note
    assert "one sentence with the central idea of the Reel" in note
    assert "research questions" not in note
    assert spec == make_spec(one_line_summary="The widget is fast")


def test_a_summary_that_only_says_not_stated_gets_one_more_call():
    first = make_spec(one_line_summary="Not stated.")
    second = make_spec(one_line_summary="The widget is fast")
    provider = FakeProvider([first.model_dump_json(), second.model_dump_json()])
    assert extract_spec(EVIDENCE, provider).one_line_summary == "The widget is fast"


def test_the_second_call_asks_for_the_summary_and_for_each_empty_list():
    first = make_spec(one_line_summary="", research_questions=[], data_to_collect=[])
    second = make_spec(one_line_summary="The widget is fast")
    provider = FakeProvider([first.model_dump_json(), second.model_dump_json()])
    spec = extract_spec(EVIDENCE, provider)
    note = provider.calls[1][0].split("</evidence>")[-1]
    assert "one_line_summary and research_questions and data_to_collect" in note
    assert "at least 3 research questions and at least 2 data items to collect" in note
    assert spec == make_spec(one_line_summary="The widget is fast")


def test_two_answers_with_no_summary_keep_the_first_answer():
    first = make_spec(one_line_summary="")
    provider = FakeProvider([first.model_dump_json()] * 3)
    assert extract_spec(EVIDENCE, provider) == first
    assert len(provider.calls) == 3


def test_an_empty_summary_with_no_entity_and_no_claim_gets_no_second_call():
    sparse = make_spec(one_line_summary="", entities=[], claims=[])
    provider = FakeProvider([sparse.model_dump_json()])
    assert extract_spec(EVIDENCE, provider).one_line_summary == ""
    assert len(provider.calls) == 1
