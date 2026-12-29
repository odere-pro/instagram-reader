from pathlib import Path

import pytest

from fetch.cookies import BadCookies, read_cookies

pytestmark = pytest.mark.req("RS-03")

HEAD = "# Netscape HTTP Cookie File\n"


def cookies(tmp_path: Path, expires: str) -> Path:
    path = tmp_path / "c.txt"
    row = "\t".join([".example.com", "TRUE", "/", "TRUE", expires, "n", "SYNTHETIC-VALUE"])
    path.write_text(f"{HEAD}{row}\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("expires", ["\u0661", "\u0967\u0966", "soon", "1e9"])
def test_an_expiry_that_the_library_cannot_read_is_refused(tmp_path: Path, expires: str) -> None:
    with pytest.raises(BadCookies) as caught:
        read_cookies(cookies(tmp_path, expires))
    assert "line 2" in str(caught.value) and "SYNTHETIC" not in str(caught.value)


@pytest.mark.parametrize("expires", ["", "0", "1893456000", "1893456000.5"])
def test_a_normal_expiry_is_read(tmp_path: Path, expires: str) -> None:
    assert "SYNTHETIC-VALUE" in read_cookies(cookies(tmp_path, expires)).read()
