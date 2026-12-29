import time

import pytest

from spec.match import holds

pytestmark = pytest.mark.req("RS-10")

HELD = [
    ("it takes 1.5 gb", "1.5"),
    ("it takes 1,5 gb", "1.5"),
    ("it costs 2,500 dollars", "2500"),
    ("it costs 2500 dollars", "2,500"),
    ("it costs 12 000 kr", "12000"),
    ("orbix3.5 runs here", "Orbix 3.5"),
    ("the contextbuilder box", "Context Builder"),
    ("the context builder box", "ContextBuilder"),
    ("two llms and one api", "LLM"),
    ("the workers wait", "Worker"),
    ("temperature .7 works", ".7"),
    ("temperature 0.7 works", ".7"),
    ("it takes 1-5 minutes", "1-5"),
    ("it runs in 24 s.", "24 s"),
    ("version 3.12.1 is out", "3.12.1"),
    ("a c++ tool", "C++"),
    ("the cafe\u0301 lamp", "caf\u00e9"),
    ("the \U0001d428\U0001d42b\U0001d41b\U0001d422\U0001d431 lamp", "Orbix"),
]
NOT_HELD = [
    ("it takes 1.5 gb", "15"),
    ("it takes 1.5 gb", "5"),
    ("it takes 15 gb", "1.5"),
    ("it takes 1-5 minutes", "15"),
    ("it costs 1.50 dollars", "150"),
    ("it costs 2,500 dollars", "500"),
    ("temperature .7 works", "7"),
    ("version 3.12.1 is out", "3.12"),
    ("the file storage", "RAG"),
    ("she said so", "AI"),
    ("a trust score", "Rust"),
    ("a mysql server", "SQL"),
    ("a tender", "Ten"),
    ("it takes 1.5 gb", "1-5"),
    ("anything", "..."),
    ("anything", ""),
]


@pytest.mark.parametrize(("text", "value"), HELD)
def test_the_text_holds_the_value(text: str, value: str) -> None:
    assert holds(text, value)


@pytest.mark.parametrize(("text", "value"), NOT_HELD)
def test_the_text_does_not_hold_the_value(text: str, value: str) -> None:
    assert not holds(text, value)


def test_a_whole_word_ends_where_the_word_ends() -> None:
    assert holds("the worker waits", "Worker", whole=True)
    assert not holds("the workers wait", "Worker", whole=True)


def test_a_long_blank_does_not_slow_the_check() -> None:
    blank = "my goal is " + "_" * 400 + " by june"
    start = time.perf_counter()
    assert holds(blank, blank)
    assert not holds(blank, blank.replace("june", "july"))
    assert time.perf_counter() - start < 1
