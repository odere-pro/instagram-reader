import pytest

from gateway.fakes import FakeProvider
from gateway.shape import CutAnswer, FullContext
from spec.extract import ATTEMPTS, COMMENT_ATTEMPTS, extract_spec
from spec.fakes import EVIDENCE, NGRAM, make_spec

pytestmark = pytest.mark.req("RS-10")

CUT = CutAnswer(4096)
GOOD = make_spec().model_dump_json()


def test_a_cut_first_answer_gets_another_try() -> None:
    provider = FakeProvider([CUT, GOOD])
    assert extract_spec(EVIDENCE, provider) == make_spec()
    assert "failed the schema" in provider.calls[1]["prompt"]


def test_a_run_with_cut_answers_only_ends_with_the_true_cause() -> None:
    provider = FakeProvider([CUT] * ATTEMPTS)
    with pytest.raises(CutAnswer):
        extract_spec(EVIDENCE, provider)
    assert provider.answers == []


def test_a_full_context_ends_the_run_with_no_new_try() -> None:
    provider = FakeProvider([FullContext(9000)] * ATTEMPTS)
    with pytest.raises(FullContext):
        extract_spec(EVIDENCE, provider)
    assert len(provider.calls) == 1


def test_a_cut_comment_answer_gets_another_try() -> None:
    provider = FakeProvider([make_spec(entities=[]).model_dump_json(), *[CUT] * COMMENT_ATTEMPTS])
    assert extract_spec(NGRAM, provider).comment_notes == []
    assert provider.answers == []
