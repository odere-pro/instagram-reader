import os
import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from cli.errors import (
    COOKIES_FIX,
    FFMPEG_FIX,
    FOLDER_FIX,
    KEY_FIX,
    OLLAMA_FIX,
    READ_FIX,
    SETTINGS_FIX,
    is_there,
    model_fix,
    path_text,
)
from cli.report import settings_text
from config.settings import KEY_NAME, Settings, UnreadableFile, key_source, load_settings
from gateway.llm import MODEL_ERRORS, model_context, pulled_models

State = Literal["ok", "miss", "note"]
HOST_NAME = "OLLAMA_HOST"
HOST_FIX = "Unset OLLAMA_HOST to keep the evidence on this machine"
LOCAL_HOSTS = ("", "localhost", "127.0.0.1", "::1", "0.0.0.0")  # noqa: S104
CONTEXT_NAME = "ollama_num_ctx"
NO_OUTSIDE_CALL = "No call to Instagram or OpenRouter was made."


@dataclass(frozen=True)
class Check:
    state: State
    name: str
    detail: str
    fix: str = ""


def can_write(path: Path) -> bool:
    folder = path.resolve()
    while not folder.exists():
        folder = folder.parent
    return folder.is_dir() and os.access(folder, os.W_OK)


@dataclass(frozen=True)
class Probes:
    which: Callable[[str], str | None] = shutil.which
    ollama_models: Callable[[], list[str]] = pulled_models
    model_context: Callable[[str], int] = model_context
    writable: Callable[[Path], bool] = can_write
    key_source: Callable[[], str] = key_source
    remote_host: Callable[[], str] = lambda: remote_host(os.environ)


def tool_check(name: str, probes: Probes) -> Check:
    found = probes.which(name)
    if found:
        return Check("ok", name, found)
    return Check("miss", name, "not on the PATH", FFMPEG_FIX)


def tagged(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


def model_checks(settings: Settings, probes: Probes) -> list[Check]:
    name = f"model {settings.ollama_model}"
    try:
        models = probes.ollama_models()
    except (*MODEL_ERRORS, ValueError):
        return [
            Check("miss", "Ollama", "does not answer", OLLAMA_FIX),
            Check("miss", name, "not checked, because Ollama does not answer"),
        ]
    server = Check("ok", "Ollama", f"answers, {len(models)} models")
    if tagged(settings.ollama_model) in {tagged(model) for model in models}:
        return [server, Check("ok", name, "pulled")]
    return [server, Check("miss", name, "not pulled", model_fix(settings.ollama_model))]


def model_limit(settings: Settings, probes: Probes) -> int:
    try:
        return probes.model_context(settings.ollama_model)
    except (*MODEL_ERRORS, ValueError):
        return 0


def context_check(settings: Settings, limit: int) -> Check:
    size = f"{settings.ollama_num_ctx} tokens"
    if not limit:
        return Check("ok", CONTEXT_NAME, size)
    if settings.ollama_num_ctx <= limit:
        return Check("ok", CONTEXT_NAME, f"{size}, the model can hold {limit}")
    fix = f"Set {CONTEXT_NAME} to {limit} or less in reel2spec.toml"
    return Check("miss", CONTEXT_NAME, f"{size}, but the model can hold only {limit}", fix)


def folder_check(path: Path, probes: Probes) -> Check:
    name = f"folder {path}"
    if probes.writable(path):
        return Check("ok", name, "can be written")
    return Check("miss", name, "cannot be written", FOLDER_FIX)


def key_check(probes: Probes) -> Check:
    source = probes.key_source()
    if source:
        return Check("ok", KEY_NAME, f"set in the {source}".replace("the .env", ".env"))
    return Check("note", KEY_NAME, "not set. Only `make spec-openrouter` needs it", KEY_FIX)


def cookies_check(settings: Settings) -> Check:
    path = settings.cookies_path
    if path is None:
        return Check("note", "cookies file", "not set. Only a login wall needs it")
    if is_there(path):
        return Check("ok", "cookies file", f"found at {path}")
    return Check("miss", "cookies file", f"no file at {path_text(path)}", COOKIES_FIX)


def remote_host(env: Mapping[str, str]) -> str:
    value = env.get(HOST_NAME, "").strip()
    host = urlsplit(value if "//" in value else f"//{value}").hostname or ""
    return "" if host in LOCAL_HOSTS else host


def host_checks(probes: Probes) -> list[Check]:
    host = probes.remote_host()
    if not host:
        return []
    detail = f"names {host}. The evidence and the frames leave this machine"
    return [Check("note", HOST_NAME, detail, HOST_FIX)]


def checks(settings: Settings, probes: Probes) -> list[Check]:
    return [
        tool_check("ffmpeg", probes),
        tool_check("ffprobe", probes),
        *model_checks(settings, probes),
        *host_checks(probes),
        context_check(settings, model_limit(settings, probes)),
        folder_check(settings.specs_dir, probes),
        folder_check(settings.work_dir, probes),
        folder_check(settings.log_dir, probes),
        key_check(probes),
        cookies_check(settings),
    ]


def verdict(misses: int) -> str:
    if misses == 0:
        return "All required checks pass."
    if misses == 1:
        return "1 required check fails."
    return f"{misses} required checks fail."


def report(found: list[Check]) -> int:
    for check in found:
        print(f"{check.state:<5}{check.name:<22}{check.detail}")
        if check.fix and check.state != "ok":
            print(f"     Fix: {check.fix}")
    misses = sum(check.state == "miss" for check in found)
    print(f"\n{NO_OUTSIDE_CALL}\n{verdict(misses)}")
    return 1 if misses else 0


def main(argv: Sequence[str] | None = None, probes: Probes | None = None) -> int:
    try:
        settings = load_settings()
    except ValueError as error:
        fix = READ_FIX if isinstance(error, UnreadableFile) else SETTINGS_FIX
        return report([Check("miss", "settings", settings_text(error), fix)])
    return report(checks(settings, probes or Probes()))


if __name__ == "__main__":
    sys.exit(main())
