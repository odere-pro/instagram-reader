import logging
import time
import traceback
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

HIDDEN = "[hidden]"
EXTRA_FIELD = "extra_forbidden"
LOG = logging.getLogger("reel2spec")
LOG.setLevel(logging.DEBUG)
LOG.propagate = False
LOG.addHandler(logging.NullHandler())


def utc_now() -> datetime:
    return datetime.now(UTC)


class Redacting(logging.Formatter):
    converter = staticmethod(lambda timestamp=None: time.gmtime(timestamp))

    def __init__(self, secrets: Sequence[str]) -> None:
        super().__init__("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%SZ")
        self.secrets = [secret for secret in secrets if secret]

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        for secret in self.secrets:
            text = text.replace(secret, HIDDEN)
        return text


def free_path(log_dir: Path, stem: str) -> Path:
    path = log_dir / f"{stem}.log"
    number = 2
    while path.exists():
        path = log_dir / f"{stem}-{number}.log"
        number += 1
    return path


@contextmanager
def run_log(
    log_dir: Path,
    reel: str,
    secrets: Sequence[str] = (),
    now: Callable[[], datetime] = utc_now,
) -> Iterator[Path]:
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = now().astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = free_path(log_dir, f"{stamp}-{reel}")
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(Redacting(secrets))
    LOG.addHandler(handler)
    try:
        yield path
    finally:
        LOG.removeHandler(handler)
        handler.close()


def shown_steps(loc: tuple[int | str, ...], kind: str) -> list[str]:
    steps = [str(step) for step in loc]
    return [*steps[:-1], HIDDEN] if kind == EXTRA_FIELD else steps


def last_line(error: BaseException) -> str:
    if isinstance(error, ValidationError):
        parts = [
            f"{'.'.join(shown_steps(item['loc'], item['type']))}: {item['type']}"
            for item in error.errors(include_input=False, include_url=False)
        ]
        return f"ValidationError: {error.error_count()} errors: {'; '.join(parts)}"
    return "".join(traceback.format_exception_only(type(error), error)).strip()


def safe_trace(error: BaseException) -> str:
    frames = "".join(traceback.format_tb(error.__traceback__))
    return f"{frames}{last_line(error)}"
