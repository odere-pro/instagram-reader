import subprocess
from pathlib import Path

import httpx
import ollama
import pytest
from pydantic import ValidationError
from yt_dlp.utils import DownloadError

from cli.errors import BadFolder, MissingCookies, explain
from cli.exits import exit_code
from config.fakes import fake_settings
from fetch.cookies import BadCookies
from fetch.download import CookiesRefused, LoginRequired
from fetch.reel import BadReel, reel_url
from gateway.llm import MissingKey
from gateway.shape import CutAnswer, FullContext
from kernel.models import Segment
from spec.extract import ATTEMPTS

pytestmark = pytest.mark.req("RS-19")

SETTINGS = fake_settings(ollama_model="tiny:1")


def bad_reel() -> BadReel:
    with pytest.raises(BadReel) as caught:
        reel_url("bad!")
    return caught.value


def bad_answer() -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        Segment.model_validate({"start_s": "private words of the reel"})
    return caught.value


def tool_missing(name: str) -> FileNotFoundError:
    return FileNotFoundError(2, "No such file or directory", name)


CASES = [
    (bad_reel, "Not a Reel ID or URL: 'bad!'", "https://www.instagram.com/reel/"),
    (MissingKey, "No OpenRouter key", "OPENROUTER_API_KEY in .env"),
    (lambda: MissingCookies(Path("gone.txt")), "No cookies file at gone.txt", "--cookies"),
    (lambda: LoginRequired("wall"), "Instagram asks for a login", "throwaway account"),
    (
        lambda: CookiesRefused("wall"),
        "Instagram does not accept the cookies file",
        "new cookies file",
    ),
    (
        lambda: BadCookies("line 3 is not in the Netscape format"),
        "The cookies file is not usable: line 3",
        "Netscape",
    ),
    (lambda: BadFolder(Path("out/logs")), "Cannot write to the folder out/logs", "write access"),
    (
        lambda: DownloadError("ERROR: [Instagram] C429x404: Odd reply"),
        "Instagram gave an error: [Instagram] C429x404: Odd reply",
        "log",
    ),
    (
        lambda: DownloadError("ERROR: [Instagram] x: HTTP Error 429: Too Many Requests"),
        "Instagram limits the requests",
        "Wait",
    ),
    (
        lambda: DownloadError("ERROR: [Instagram] x: HTTP Error 404: Not Found"),
        "Instagram does not give this Reel",
        "browser",
    ),
    (
        lambda: DownloadError("ERROR: [Instagram] x: This content isn't available"),
        "Instagram does not give this Reel",
        "browser",
    ),
    (
        lambda: DownloadError("ERROR: [Instagram] x: Video unavailable. It is private"),
        "Instagram does not give this Reel",
        "browser",
    ),
    (
        lambda: DownloadError(
            "ERROR: Unable to download webpage: <urlopen error [Errno 8] "
            "nodename nor servname provided, or not known>"
        ),
        "No connection to Instagram",
        "network",
    ),
    (
        lambda: DownloadError(
            "ERROR: [Instagram] x: No video formats found!; please report this issue on  "
            "https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue "
            "template. Confirm you are on the latest version using  yt-dlp -U"
        ),
        "Instagram gives no video for this post",
        "image post",
    ),
    (
        lambda: DownloadError("ERROR: something odd\nsecond line"),
        "Instagram gave an error: something odd",
        "log",
    ),
    (
        lambda: DownloadError(
            "ERROR: [Instagram] x: Odd reply; please report this issue on  https://github.com"
        ),
        "Instagram gave an error: [Instagram] x: Odd reply",
        "log",
    ),
    (lambda: tool_missing("ffmpeg"), "ffmpeg is not installed", "brew install ffmpeg"),
    (lambda: tool_missing("ffprobe"), "ffmpeg is not installed", "brew install ffmpeg"),
    (
        lambda: subprocess.CalledProcessError(1, ["ffmpeg", "-y", "-i", "v.mp4"]),
        "ffmpeg cannot read the video",
        "--keep-media",
    ),
    (
        lambda: ConnectionError("Failed to connect to Ollama."),
        "Ollama does not answer",
        "ollama serve",
    ),
    (lambda: httpx.ConnectError("refused"), "Ollama does not answer", "ollama serve"),
    (
        lambda: ollama.ResponseError("model 'tiny:1' not found", 404),
        "The model tiny:1 is not in Ollama",
        "ollama pull tiny:1",
    ),
    (
        lambda: ollama.ResponseError("out of memory", 500),
        "Ollama gave an error: status 500: out of memory",
        "log",
    ),
    (
        lambda: CutAnswer(4096),
        "The local model cut its answer at the limit of 4096 tokens",
        "ollama_model",
    ),
    (
        lambda: FullContext(9000),
        "The prompt and the answer do not fit in the context of 9000 tokens",
        "larger ollama_num_ctx in reel2spec.toml",
    ),
    (lambda: httpx.ReadTimeout("slow"), "The model did not answer in time", "again"),
    (bad_answer, f"The model gave no valid spec in {ATTEMPTS} tries", "again"),
    (lambda: tool_missing("other.txt"), "FileNotFoundError: [Errno 2]", "--verbose"),
    (lambda: RuntimeError("boom\nsecond line"), "RuntimeError: boom", "--verbose"),
    (lambda: RuntimeError(""), "RuntimeError", "--verbose"),
]


@pytest.mark.parametrize(("make", "cause", "fix"), CASES)
def test_each_known_failure_gives_a_cause_and_a_fix(make, cause: str, fix: str) -> None:
    problem = explain(make(), SETTINGS)
    assert problem.cause.startswith(cause)
    assert fix in problem.fix
    assert "\n" not in problem.cause + problem.fix
    assert not problem.cause.endswith(".")
    assert not problem.fix.endswith(".")


def test_a_bad_answer_never_shows_its_text() -> None:
    problem = explain(bad_answer(), SETTINGS)
    assert "private words" not in problem.cause + problem.fix


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (BadCookies("line 3"), 3),
        (BadFolder(Path("work")), 3),
        (CookiesRefused("wall"), 2),
        (LoginRequired("wall"), 2),
        (RuntimeError("boom"), 1),
    ],
)
def test_each_kind_of_failure_has_its_exit_code(error: Exception, code: int) -> None:
    assert exit_code(error) == code
