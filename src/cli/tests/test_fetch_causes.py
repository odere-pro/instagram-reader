import pytest
from yt_dlp.utils import DownloadError

from cli.errors import explain
from config.fakes import fake_settings

pytestmark = pytest.mark.req("RS-19")

BUSY = "Instagram has an error on its side"
CUT = "The download stopped before the end"
GONE = "Instagram does not give this Reel"
LIMIT = "Instagram limits the requests"
NO_VIDEO = "Instagram gives no video for this post"
OTHER = "Instagram gave an error: "
SAVE = "The video cannot be saved: "

CASES = [
    ("ERROR: [Instagram] x: HTTP Error 503: Service Unavailable", BUSY),
    ("ERROR: unable to download video data: HTTP Error 500: Internal Server Error", BUSY),
    ("ERROR: \r[download] Got error: 1024 bytes read, 2048 more expected", CUT),
    ("ERROR: \r[download] Got error: Downloaded 10 bytes, expected 20 bytes", CUT),
    ("ERROR: content too short (expected 20 bytes and served 10)", CUT),
    ("ERROR: Did not get any data blocks", CUT),
    ("ERROR: [Instagram] x: There is no video in this post", NO_VIDEO),
    (
        "ERROR: unable to open for writing: [Errno 28] No space left on device: "
        "'/private/tmp/work/a.mp4'",
        f"{SAVE}unable to open for writing: [Errno 28] No space left on device",
    ),
    ("ERROR: odd reply for '/Users/x/private stuff/a.mp4'", f"{OTHER}odd reply"),
    ("ERROR: odd reply for /private/tmp/a.mp4", f"{OTHER}odd reply"),
    ("ERROR: [download] C404x429: odd reply", f"{OTHER}[download] C404x429: odd reply"),
    ("ERROR: odd reply for C404x429 and 429-404", f"{OTHER}odd reply"),
    ("ERROR: odd reply for https://www.instagram.com/reel/private/", f"{OTHER}odd reply"),
    ("\x1b[0;31mERROR:\x1b[0m [Instagram] x: odd reply", f"{OTHER}[Instagram] x: odd reply"),
    ("\x1b[0;31mERROR:\x1b[0m [Instagram] x: HTTP Error 404: Not Found", GONE),
    ("ERROR: [Instagram] x: This account is private", GONE),
    ("ERROR: [Instagram] x: HTTP Error 429: Too Many Requests", LIMIT),
    ("ERROR: \r[download] Got error: The read operation timed out", "No connection to Instagram"),
]


@pytest.mark.parametrize(("text", "cause"), CASES)
def test_a_download_error_gives_its_true_cause(text: str, cause: str) -> None:
    problem = explain(DownloadError(text), fake_settings())
    assert problem.cause.startswith(cause)
    assert "\x1b" not in problem.cause
    assert problem.fix
