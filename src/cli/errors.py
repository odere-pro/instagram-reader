import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError
from yt_dlp.utils import DownloadError, YoutubeDLError

from config.settings import COOKIES_NAME, KEY_NAME, Settings
from fetch.cookies import BadCookies
from fetch.download import CookiesRefused, LoginRequired, error_text
from fetch.reel import BadReel
from gateway.llm import MODEL_ERRORS, MissingKey, ResponseError
from gateway.openrouter import ProviderError
from gateway.shape import CutAnswer, FullContext
from gateway.transport import ConnectError, TimeoutException
from spec.extract import ATTEMPTS

FFMPEG_FIX = "Install it: brew install ffmpeg"
OLLAMA_FIX = "Start it with `ollama serve`, then run again"
KEY_FIX = f"Set {KEY_NAME} in .env, in the shell or as a make parameter"
COOKIES_FIX = f"Check --cookies or {COOKIES_NAME}"
FOLDER_FIX = "Give yourself write access to the folder, or change it in reel2spec.toml"
SETTINGS_FIX = "Correct reel2spec.toml"
READ_FIX = "Give yourself read access to the file, and save it as UTF-8 text"
LOGIN_FIX = (
    "Export a cookies file from a throwaway account, "
    f"then pass it with --cookies or {COOKIES_NAME}"
)
REFUSED_FIX = "Export a new cookies file from an account that can open this Reel"
BAD_COOKIES_FIX = "Export the cookies file again in the Netscape format"
LOG_FIX = "See the log, or run again with --verbose"
AGAIN_FIX = "Run again. The log holds the detail"
SLOW_FIX = "Run again, or set a longer ollama_timeout_s in reel2spec.toml"
CUT_FIX = "Set another ollama_model in reel2spec.toml, or run again with --openrouter"
CONTEXT_FIX = "Set a larger ollama_num_ctx in reel2spec.toml"
NETWORK_FIX = "Check the network, then run again"
SAVE_FIX = "Free some disk space and give yourself write access to work_dir"

VALUE_MARKS = re.compile(r"[=;%]")
VIDEO_TOOLS = ("ffmpeg", "ffprobe")
COLOUR = re.compile(r"\x1b\[[0-9;]*m")
FILE_OR_LINK = re.compile(r"""(?<!\w)(['"])[^'"]*/[^'"]*\1|\S*/\S*""")
SAVE_MARKS = ("unable to open for writing", "no space left on device", "permission denied")
RATE_MARKS = ("http error 429", "too many requests")
BUSY_MARK = "http error 5"
NETWORK_MARKS = (
    "urlopen error",
    "getaddrinfo",
    "name resolution",
    "nodename nor servname",
    "network is unreachable",
    "connection refused",
    "connection reset",
    "timed out",
)
CUT_MARKS = (
    "bytes read",
    "bytes, expected",
    "content too short",
    "did not get any data blocks",
)
GONE_MARKS = (
    "http error 404",
    "not found",
    "unavailable",
    "not available",
    "isn't available",
    "private",
)
NO_VIDEO_MARKS = ("no video formats found", "there is no video in this post")
ERROR_HEAD = "ERROR:"
REPORT_TAIL = "; please report this issue"


@dataclass(frozen=True)
class Problem:
    cause: str
    fix: str


def path_text(path: Path) -> str:
    is_path = not VALUE_MARKS.search(str(path)) and (path.suffix or len(path.parts) > 1)
    return str(path) if is_path else "the given path"


def is_there(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


class MissingCookies(Exception):
    def __init__(self, path: Path) -> None:
        super().__init__(f"No cookies file at {path_text(path)}")


class BadFolder(Exception):
    def __init__(self, path: Path) -> None:
        super().__init__(f"Cannot write to the folder {path}")
        self.path = path


SETUP_ERRORS = (BadReel, MissingKey, MissingCookies, BadCookies, BadFolder)
STEP_ERRORS = (
    *SETUP_ERRORS,
    *MODEL_ERRORS,
    LoginRequired,
    YoutubeDLError,
    ProviderError,
    subprocess.SubprocessError,
    RuntimeError,
    LookupError,
    ValueError,
    TypeError,
    AttributeError,
    ArithmeticError,
    AssertionError,
    ImportError,
)


def model_fix(name: str) -> str:
    return f"Pull it: ollama pull {name}"


def first_line(error: Exception) -> str:
    lines = str(error).strip().splitlines()
    return lines[0].strip().rstrip(".") if lines else ""


def plain(error: Exception) -> str:
    line = first_line(error)
    return f"{type(error).__name__}: {line}" if line else type(error).__name__


def fetch_text(error: DownloadError) -> str:
    text = COLOUR.sub("", str(error)).strip().removeprefix(ERROR_HEAD).strip()
    line = text.splitlines()[0] if text else ""
    return line.split(REPORT_TAIL)[0].strip().rstrip(".")


def fetch_problem(error: DownloadError) -> Problem:
    text = FILE_OR_LINK.sub("", COLOUR.sub("", error_text(error)))
    if any(mark in text for mark in SAVE_MARKS):
        return Problem(f"The video cannot be saved: {fetch_text(error)}", SAVE_FIX)
    if any(mark in text for mark in NO_VIDEO_MARKS):
        return Problem(
            "Instagram gives no video for this post",
            "Give a Reel or a post with a video. The tool does not read an image post",
        )
    if any(mark in text for mark in RATE_MARKS):
        return Problem("Instagram limits the requests", "Wait some minutes, then run again")
    if BUSY_MARK in text:
        return Problem("Instagram has an error on its side", "Wait some minutes, then run again")
    if any(mark in text for mark in NETWORK_MARKS):
        return Problem("No connection to Instagram", NETWORK_FIX)
    if any(mark in text for mark in CUT_MARKS):
        return Problem("The download stopped before the end", NETWORK_FIX)
    if any(mark in text for mark in GONE_MARKS):
        return Problem(
            "Instagram does not give this Reel",
            "Open the Reel in a browser and check that it is public",
        )
    return Problem(f"Instagram gave an error: {fetch_text(error)}", LOG_FIX)


def ollama_problem(error: ResponseError, settings: Settings) -> Problem:
    if error.status_code == 404:
        name = settings.ollama_model
        return Problem(f"The model {name} is not in Ollama", model_fix(name))
    return Problem(
        f"Ollama gave an error: status {error.status_code}: {first_line(error)}", LOG_FIX
    )


def tool_of(error: Exception) -> str:
    if isinstance(error, FileNotFoundError):
        return Path(str(error.filename or "")).name
    if isinstance(error, subprocess.CalledProcessError):
        command = error.cmd if isinstance(error.cmd, (list, tuple)) else [error.cmd]
        return Path(str(command[0])).name if command else ""
    return ""


def setup_problem(error: Exception) -> Problem | None:
    if isinstance(error, BadReel):
        return Problem(error.cause, error.fix)
    if isinstance(error, MissingKey):
        return Problem("No OpenRouter key", KEY_FIX)
    if isinstance(error, MissingCookies):
        return Problem(first_line(error), COOKIES_FIX)
    if isinstance(error, BadCookies):
        return Problem(first_line(error), BAD_COOKIES_FIX)
    if isinstance(error, BadFolder):
        return Problem(first_line(error), FOLDER_FIX)
    return None


def source_problem(error: Exception) -> Problem | None:
    if isinstance(error, CookiesRefused):
        return Problem("Instagram does not accept the cookies file", REFUSED_FIX)
    if isinstance(error, LoginRequired):
        return Problem("Instagram asks for a login", LOGIN_FIX)
    if isinstance(error, DownloadError):
        return fetch_problem(error)
    if tool_of(error) not in VIDEO_TOOLS:
        return None
    if isinstance(error, FileNotFoundError):
        return Problem("ffmpeg is not installed", FFMPEG_FIX)
    return Problem("ffmpeg cannot read the video", "Run again with --keep-media and see the log")


def model_problem(error: Exception, settings: Settings) -> Problem | None:
    if isinstance(error, CutAnswer):
        return Problem(first_line(error), CUT_FIX)
    if isinstance(error, FullContext):
        return Problem(first_line(error), CONTEXT_FIX)
    if isinstance(error, ResponseError):
        return ollama_problem(error, settings)
    if isinstance(error, (ConnectionError, ConnectError)):
        return Problem("Ollama does not answer", OLLAMA_FIX)
    if isinstance(error, (TimeoutError, TimeoutException)):
        return Problem("The model did not answer in time", SLOW_FIX)
    if isinstance(error, ValidationError):
        return Problem(f"The model gave no valid spec in {ATTEMPTS} tries", AGAIN_FIX)
    return None


def tool_output(error: Exception) -> str:
    text = error.stderr if isinstance(error, subprocess.CalledProcessError) else ""
    return f"\n{text.strip()}" if isinstance(text, str) and text.strip() else ""


def explain(error: Exception, settings: Settings) -> Problem:
    known = setup_problem(error) or source_problem(error) or model_problem(error, settings)
    return known or Problem(plain(error), LOG_FIX)
