from enum import StrEnum


class Code(StrEnum):
    OK = "ok"
    STEP_FAILED = "step_failed"
    LOGIN_WALL = "login_wall"
    BAD_SETUP = "bad_setup"
