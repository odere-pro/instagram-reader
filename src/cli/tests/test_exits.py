from pathlib import Path

import pytest

from cli.errors import MissingCookies
from cli.exits import EXIT_CODES, code_of, exit_code
from fetch.download import LoginRequired
from fetch.reel import BadReel, reel_url
from gateway.llm import MissingKey
from kernel.codes import Code

pytestmark = pytest.mark.req("RS-24")


def bad_reel() -> BadReel:
    with pytest.raises(BadReel) as caught:
        reel_url("bad!")
    return caught.value


def test_each_code_maps_once_to_one_exit_code() -> None:
    assert set(EXIT_CODES) == set(Code)
    assert EXIT_CODES == {Code.OK: 0, Code.STEP_FAILED: 1, Code.LOGIN_WALL: 2, Code.BAD_SETUP: 3}
    assert sorted(EXIT_CODES.values()) == [0, 1, 2, 3]


@pytest.mark.parametrize(
    ("make", "code"),
    [
        (bad_reel, Code.BAD_SETUP),
        (MissingKey, Code.BAD_SETUP),
        (lambda: MissingCookies(Path("gone.txt")), Code.BAD_SETUP),
        (lambda: LoginRequired("wall"), Code.LOGIN_WALL),
        (lambda: RuntimeError("boom"), Code.STEP_FAILED),
        (lambda: ConnectionError("x"), Code.STEP_FAILED),
    ],
)
def test_each_known_error_has_one_code(make, code: Code) -> None:
    error = make()
    assert code_of(error) is code
    assert exit_code(error) == EXIT_CODES[code]
