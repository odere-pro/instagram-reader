from collections.abc import Mapping

from cli.errors import SETUP_ERRORS
from fetch.download import LoginRequired
from kernel.codes import Code

EXIT_CODES: Mapping[Code, int] = {
    Code.OK: 0,
    Code.STEP_FAILED: 1,
    Code.LOGIN_WALL: 2,
    Code.BAD_SETUP: 3,
}


def code_of(error: Exception) -> Code:
    if isinstance(error, SETUP_ERRORS):
        return Code.BAD_SETUP
    if isinstance(error, LoginRequired):
        return Code.LOGIN_WALL
    return Code.STEP_FAILED


def exit_code(error: Exception) -> int:
    return EXIT_CODES[code_of(error)]
