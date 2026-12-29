from pathlib import Path

import pytest

from config.settings import MAX_OUTPUT_TOKENS, Settings, load_settings

pytestmark = pytest.mark.req("RS-02")

MODEL_LINES = (
    'openrouter_model = "r/one"\nollama_model = "local:1"\nwhisper_model = "whisper-1"\n'
    'whisper_compute_type = "float32"\n'
)


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "reel2spec.toml"
    path.write_text(MODEL_LINES + text)
    return path


def test_a_missing_file_gives_a_setup_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_settings(tmp_path / "missing.toml", env={})


@pytest.mark.parametrize(
    "key", ["openrouter_model", "ollama_model", "whisper_model", "whisper_compute_type"]
)
def test_a_missing_model_key_gives_a_setup_error_and_no_default(tmp_path: Path, key: str) -> None:
    lines = [line for line in MODEL_LINES.splitlines() if not line.startswith(key)]
    path = tmp_path / "reel2spec.toml"
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match=key):
        load_settings(path, env={})


def test_the_project_file_holds_each_model_key() -> None:
    root = Path(__file__).resolve().parents[3]
    settings = load_settings(root / "reel2spec.toml", env={})
    assert settings.openrouter_model and settings.ollama_model and settings.whisper_model


def test_the_project_file_sets_float32() -> None:
    root = Path(__file__).resolve().parents[3]
    assert load_settings(root / "reel2spec.toml", env={}).whisper_compute_type == "float32"


@pytest.mark.parametrize("value", ["int8", "float16"])
def test_compute_type_accepts_the_closed_set(tmp_path: Path, value: str) -> None:
    text = MODEL_LINES.replace('"float32"', f'"{value}"')
    path = tmp_path / "reel2spec.toml"
    path.write_text(text)
    assert load_settings(path, env={}).whisper_compute_type == value


@pytest.mark.parametrize("value", ["int4", "bfloat16", ""])
def test_compute_type_outside_the_set_gives_a_setup_error(tmp_path: Path, value: str) -> None:
    path = tmp_path / "reel2spec.toml"
    path.write_text(MODEL_LINES.replace('"float32"', f'"{value}"'))
    with pytest.raises(ValueError, match="whisper_compute_type"):
        load_settings(path, env={})


def test_defaults(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={})
    assert settings.openrouter_model == "r/one"
    assert settings.ollama_model == "local:1"
    assert settings.whisper_model == "whisper-1"
    assert settings.cookies_path is None
    assert settings.max_frames == 60
    assert settings.max_comments == 20
    assert settings.ollama_timeout_s == 600
    assert settings.ollama_num_ctx == 32768
    assert settings.work_dir == Path("work")
    assert settings.specs_dir == Path("specs")
    assert settings.log_dir == Path("out/logs")
    assert settings.openrouter_api_key is None


def test_toml_replaces_default(tmp_path: Path) -> None:
    path = tmp_path / "reel2spec.toml"
    path.write_text(
        'max_frames = 4\nwork_dir = "w"\nollama_model = "x:1"\n'
        'openrouter_model = "r/one"\nwhisper_model = "whisper-1"\n'
        'whisper_compute_type = "float32"\n'
    )
    settings = load_settings(path, env={})
    assert settings.max_frames == 4
    assert settings.work_dir == Path("w")
    assert settings.ollama_model == "x:1"


def test_toml_unknown_key(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_settings(write(tmp_path, "bogus = 1\n"), env={})


def test_toml_bad_value(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_settings(write(tmp_path, "max_frames = 0\n"), env={})


def test_toml_bad_syntax(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_settings(write(tmp_path, "max_frames = \n"), env={})


def test_cookies_env_wins(tmp_path: Path) -> None:
    path = write(tmp_path, 'cookies_path = "file.txt"\n')
    settings = load_settings(path, env={"REEL2SPEC_COOKIES": "env.txt"})
    assert settings.cookies_path == Path("env.txt")


def test_cookies_from_file(tmp_path: Path) -> None:
    path = write(tmp_path, 'cookies_path = "file.txt"\n')
    assert load_settings(path, env={}).cookies_path == Path("file.txt")


def test_api_key_from_env(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={"OPENROUTER_API_KEY": "k-123"})
    assert settings.openrouter_api_key is not None
    assert settings.openrouter_api_key.get_secret_value() == "k-123"


def test_api_key_empty_is_none(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={"OPENROUTER_API_KEY": ""})
    assert settings.openrouter_api_key is None


def test_api_key_in_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_settings(write(tmp_path, 'openrouter_api_key = "k"\n'), env={})


def test_secret_not_in_repr_or_str(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={"OPENROUTER_API_KEY": "sk-unique-77"})
    assert isinstance(settings, Settings)
    assert "sk-unique-77" not in repr(settings)
    assert "sk-unique-77" not in str(settings)


def test_settings_frozen(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={})
    with pytest.raises(ValueError):
        settings.max_frames = 3  # type: ignore[misc]


def env_file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / ".env"
    path.write_text(text)
    return path


def key_of(settings: Settings) -> str | None:
    key = settings.openrouter_api_key
    return None if key is None else key.get_secret_value()


def test_api_key_from_env_file(tmp_path: Path) -> None:
    path = env_file(tmp_path, "OPENROUTER_API_KEY=k-file-1\n")
    settings = load_settings(write(tmp_path, ""), env={}, env_file=path)
    assert key_of(settings) == "k-file-1"


def test_environment_wins_over_env_file(tmp_path: Path) -> None:
    path = env_file(tmp_path, "OPENROUTER_API_KEY=k-file-1\nREEL2SPEC_COOKIES=file.txt\n")
    env = {"OPENROUTER_API_KEY": "k-shell-2", "REEL2SPEC_COOKIES": "shell.txt"}
    settings = load_settings(write(tmp_path, ""), env=env, env_file=path)
    assert key_of(settings) == "k-shell-2"
    assert settings.cookies_path == Path("shell.txt")


def test_empty_environment_value_lets_the_env_file_answer(tmp_path: Path) -> None:
    path = env_file(tmp_path, "OPENROUTER_API_KEY=k-file-1\n")
    settings = load_settings(
        write(tmp_path, ""), env={"OPENROUTER_API_KEY": ""}, env_file=path
    )
    assert key_of(settings) == "k-file-1"


def test_cookies_from_env_file_win_over_toml(tmp_path: Path) -> None:
    toml = write(tmp_path, 'cookies_path = "toml.txt"\n')
    path = env_file(tmp_path, "REEL2SPEC_COOKIES=file.txt\n")
    assert load_settings(toml, env={}, env_file=path).cookies_path == Path("file.txt")


@pytest.mark.parametrize(
    "line",
    [
        'OPENROUTER_API_KEY="k-file-1"',
        "OPENROUTER_API_KEY='k-file-1'",
        "export OPENROUTER_API_KEY=k-file-1",
        "  OPENROUTER_API_KEY = k-file-1  ",
        "OPENROUTER_API_KEY=k-file-1 # my key",
        "OPENROUTER_API_KEY=k-file-1\t# my key",
        'OPENROUTER_API_KEY="k-file-1" # my key',
        "OPENROUTER_API_KEY='k-file-1' # it's \"my\" key",
    ],
)
def test_env_file_line_forms(tmp_path: Path, line: str) -> None:
    path = env_file(tmp_path, f"# a note\n\n{line}\n")
    assert key_of(load_settings(write(tmp_path, ""), env={}, env_file=path)) == "k-file-1"


@pytest.mark.parametrize("value", [" # my key", "\t# my key", '"" # my key', "''", "  "])
def test_a_key_with_no_value_and_a_note_is_not_set(tmp_path: Path, value: str) -> None:
    from config.settings import key_source

    path = env_file(tmp_path, f"OPENROUTER_API_KEY={value}\n")
    settings = load_settings(write(tmp_path, ""), env={}, env_file=path)
    assert settings.openrouter_api_key is None
    assert key_source({}, path) == ""


def test_a_quoted_value_keeps_a_hash_mark(tmp_path: Path) -> None:
    path = env_file(tmp_path, 'REEL2SPEC_COOKIES="my # file.txt" # note\n')
    settings = load_settings(write(tmp_path, ""), env={}, env_file=path)
    assert settings.cookies_path == Path("my # file.txt")


@pytest.mark.parametrize("place", ["environment", "env file", "toml"])
def test_a_home_mark_in_the_cookies_path_is_opened(tmp_path: Path, monkeypatch, place) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    env = {"REEL2SPEC_COOKIES": "~/c.txt"} if place == "environment" else {}
    path = env_file(tmp_path, "REEL2SPEC_COOKIES=~/c.txt\n" if place == "env file" else "")
    toml = write(tmp_path, 'cookies_path = "~/c.txt"\n' if place == "toml" else "")
    assert load_settings(toml, env=env, env_file=path).cookies_path == tmp_path / "c.txt"


def test_a_home_mark_of_an_unknown_user_stays(tmp_path: Path) -> None:
    env = {"REEL2SPEC_COOKIES": "~no-such-user-x1/c.txt"}
    settings = load_settings(write(tmp_path, ""), env=env)
    assert settings.cookies_path == Path("~no-such-user-x1/c.txt")


@pytest.mark.parametrize("value", ["0", "-1", "inf", "nan", '"soon"'])
def test_a_time_limit_that_is_no_limit_is_refused(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValueError, match="ollama_timeout_s"):
        load_settings(write(tmp_path, f"ollama_timeout_s = {value}\n"), env={})


@pytest.mark.parametrize("value", ["0", "-1", str(MAX_OUTPUT_TOKENS), "9000.5", '"big"'])
def test_a_context_with_no_room_for_a_prompt_is_refused(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValueError, match="ollama_num_ctx"):
        load_settings(write(tmp_path, f"ollama_num_ctx = {value}\n"), env={})


def test_the_project_file_sets_the_context_of_the_local_model() -> None:
    root = Path(__file__).resolve().parents[3]
    assert "ollama_num_ctx = " in (root / "reel2spec.toml").read_text()


def test_env_file_keeps_two_names_only(tmp_path: Path) -> None:
    path = env_file(tmp_path, "max_frames=1\nOTHER=x\nnot a line\nOPENROUTER_API_KEY=\n")
    settings = load_settings(write(tmp_path, ""), env={}, env_file=path)
    assert settings.max_frames == 60
    assert settings.openrouter_api_key is None


def test_no_env_file_is_fine(tmp_path: Path) -> None:
    settings = load_settings(write(tmp_path, ""), env={}, env_file=tmp_path / "gone.env")
    assert settings.openrouter_api_key is None


def test_env_file_key_not_in_repr(tmp_path: Path) -> None:
    path = env_file(tmp_path, "OPENROUTER_API_KEY=sk-unique-88\n")
    settings = load_settings(write(tmp_path, ""), env={}, env_file=path)
    assert "sk-unique-88" not in repr(settings)


def test_dot_env_of_the_run_folder_is_the_default(tmp_path: Path, monkeypatch) -> None:
    from config import settings as config

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "ENV_FILE", Path(".env"))
    env_file(tmp_path, "OPENROUTER_API_KEY=k-file-1\n")
    assert key_of(load_settings(write(tmp_path, ""), env={})) == "k-file-1"


def test_key_source_names_the_place_and_never_the_value(tmp_path: Path) -> None:
    from config.settings import key_source

    path = env_file(tmp_path, "OPENROUTER_API_KEY=k-file-1\n")
    assert key_source({"OPENROUTER_API_KEY": "k-shell-2"}, path) == "environment"
    assert key_source({}, path) == ".env"
    assert key_source({}, tmp_path / "gone.env") == ""


@pytest.mark.req("RS-19")
@pytest.mark.parametrize("name", ["OPENROUTER_API_KEY", "REEL2SPEC_COOKIES"])
def test_an_error_of_the_settings_shows_no_value(tmp_path, name) -> None:
    path = tmp_path / "reel2spec.toml"
    path.write_text('openrouter_model = "fake/router-1"\n')
    with pytest.raises(ValueError) as caught:
        load_settings(path, env={name: "synthetic-value-0000"}, env_file=tmp_path / "none")
    assert "whisper_model" in str(caught.value)
    assert "0000" not in str(caught.value)


@pytest.mark.parametrize("name", ["work_dir", "specs_dir", "log_dir"])
def test_a_home_mark_in_each_folder_is_opened(tmp_path: Path, monkeypatch, name: str) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    settings = load_settings(write(tmp_path, f'{name} = "~/here"\n'), env={})
    assert getattr(settings, name) == tmp_path / "here"


def test_an_empty_cookies_path_is_not_set(tmp_path: Path) -> None:
    assert load_settings(write(tmp_path, 'cookies_path = ""\n'), env={}).cookies_path is None
