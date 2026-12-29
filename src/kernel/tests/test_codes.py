import pytest

from kernel.codes import Code

pytestmark = pytest.mark.req("RS-24")


def test_the_closed_set_of_codes() -> None:
    assert [code.value for code in Code] == ["ok", "step_failed", "login_wall", "bad_setup"]


def test_a_code_is_a_string() -> None:
    assert Code.LOGIN_WALL == "login_wall"
    assert Code("bad_setup") is Code.BAD_SETUP
