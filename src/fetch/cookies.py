import re
from io import StringIO
from pathlib import Path

HTTP_ONLY = "#HttpOnly_"
FIELDS = 7
FLAGS = ("TRUE", "FALSE")
EXPIRES = re.compile(r"(?:[0-9]+(?:\.[0-9]+)?)?")


class BadCookies(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(f"The cookies file is not usable: {reason}")


def is_cookie(line: str) -> bool:
    fields = line.split("\t")
    if len(fields) != FIELDS:
        return False
    domain, all_hosts, _, secure, expires, _, _ = fields
    return (
        all_hosts in FLAGS
        and secure in FLAGS
        and domain.startswith(".") == (all_hosts == "TRUE")
        and EXPIRES.fullmatch(expires) is not None
    )


def read_cookies(path: Path) -> StringIO:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise BadCookies(f"it cannot be read ({type(error).__name__})") from None
    except UnicodeDecodeError:
        raise BadCookies("it is no text file") from None
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.rstrip("\r").removeprefix(HTTP_ONLY)
        if line.strip() and not line.startswith("#") and not is_cookie(line):
            raise BadCookies(f"line {number} is not in the Netscape format")
    return StringIO(text.replace("\r\n", "\n"))
