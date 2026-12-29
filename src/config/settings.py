import os
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

DEFAULT_PATH = Path("reel2spec.toml")
ENV_FILE = Path(".env")
KEY_NAME = "OPENROUTER_API_KEY"
COOKIES_NAME = "REEL2SPEC_COOKIES"
ENV_NAMES = (KEY_NAME, COOKIES_NAME)
MAX_OUTPUT_TOKENS = 4096
QUOTED = re.compile(r"""(['"])(.*?)\1\s*(?:#.*)?""")
NOTE = re.compile(r"\s#")


class UnreadableFile(ValueError):
    def __init__(self, path: Path, error: Exception) -> None:
        super().__init__(f"cannot read {path}: {type(error).__name__}")


def file_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise UnreadableFile(path, error) from None


def home_path(path: Path) -> Path:
    try:
        return path.expanduser()
    except RuntimeError:
        return path


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    openrouter_model: str
    ollama_model: str
    ollama_timeout_s: float = Field(600, gt=0, allow_inf_nan=False)
    ollama_num_ctx: int = Field(32768, gt=MAX_OUTPUT_TOKENS)
    whisper_model: str
    whisper_compute_type: Literal["float32", "int8", "float16"]
    cookies_path: Path | None = None
    max_frames: int = Field(60, ge=1)
    max_comments: int = Field(20, ge=0)
    work_dir: Path = Path("work")
    specs_dir: Path = Path("specs")
    log_dir: Path = Path("out/logs")
    openrouter_api_key: SecretStr | None = None

    @field_validator("cookies_path", mode="before")
    @classmethod
    def no_empty_path(cls, path: object) -> object:
        return None if isinstance(path, str) and not path.strip() else path

    @field_validator("cookies_path", "work_dir", "specs_dir", "log_dir")
    @classmethod
    def open_home(cls, path: Path | None) -> Path | None:
        return None if path is None else home_path(path)


def read_file(path: Path | None) -> dict[str, object]:
    target = DEFAULT_PATH if path is None else path
    if not target.exists():
        return {}
    try:
        return tomllib.loads(file_text(target))
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"bad TOML in {target}: {error}") from error


def unquoted(value: str) -> str:
    quoted = QUOTED.fullmatch(value.strip())
    if quoted:
        return quoted.group(2)
    return NOTE.split(value, maxsplit=1)[0].strip()


def read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in file_text(path).splitlines():
        name, mark, value = raw.strip().removeprefix("export ").partition("=")
        if mark and name.strip() in ENV_NAMES:
            values[name.strip()] = unquoted(value)
    return values


def key_source(env: Mapping[str, str] | None = None, env_file: Path | None = None) -> str:
    environment = os.environ if env is None else env
    if environment.get(KEY_NAME):
        return "environment"
    if read_env_file(ENV_FILE if env_file is None else env_file).get(KEY_NAME):
        return ".env"
    return ""


def load_settings(
    path: Path | None = None,
    env: Mapping[str, str] | None = None,
    env_file: Path | None = None,
) -> Settings:
    environment = os.environ if env is None else env
    from_file = read_env_file(ENV_FILE if env_file is None else env_file)
    values = read_file(path)
    if "openrouter_api_key" in values:
        raise ValueError(f"openrouter_api_key must come from {KEY_NAME} only")
    cookies = environment.get(COOKIES_NAME) or from_file.get(COOKIES_NAME)
    if cookies:
        values["cookies_path"] = cookies
    key = environment.get(KEY_NAME) or from_file.get(KEY_NAME)
    if key:
        values["openrouter_api_key"] = key
    return Settings.model_validate(values)
