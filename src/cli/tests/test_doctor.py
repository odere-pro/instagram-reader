from dataclasses import replace
from pathlib import Path

import pytest

from cli.doctor import Probes, main
from config.fakes import FAKE_MODEL_LINES, FAKE_MODELS

pytestmark = pytest.mark.req("RS-20")

MODEL = "tiny:1"


def model_lines(ollama: str) -> str:
    return FAKE_MODEL_LINES.replace(FAKE_MODELS["ollama_model"], ollama)


def all_ok() -> Probes:
    return Probes(
        which=lambda name: f"/bin/{name}",
        ollama_models=lambda: [MODEL, "other:2"],
        model_context=lambda name: 262144,
        writable=lambda path: True,
        key_source=lambda: "",
    )


def down() -> list[str]:
    raise ConnectionError("no server")


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reel2spec.toml").write_text(model_lines(MODEL))
    return tmp_path


def run(probes: Probes, capsys) -> tuple[int, str]:
    code = main([], probes)
    return code, capsys.readouterr().out


def rows(out: str, mark: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith(f"{mark} ")]


def test_all_required_checks_pass(project, capsys) -> None:
    code, out = run(all_ok(), capsys)
    assert code == 0
    assert len(rows(out, "ok")) == 8
    assert rows(out, "miss") == []
    assert f"model {MODEL}" in out
    assert "All required checks pass." in out


def test_optional_items_are_notes_and_do_not_fail(project, capsys) -> None:
    code, out = run(all_ok(), capsys)
    notes = rows(out, "note")
    assert code == 0
    assert len(notes) == 2
    assert "OPENROUTER_API_KEY" in notes[0] and "not set" in notes[0]
    assert "cookies" in notes[1] and "not set" in notes[1]


def test_says_that_it_made_no_outside_call(project, capsys) -> None:
    _, out = run(all_ok(), capsys)
    assert "No call to Instagram or OpenRouter" in out


@pytest.mark.parametrize("tool", ["ffmpeg", "ffprobe"])
def test_a_missing_tool_fails_with_its_fix(project, capsys, tool: str) -> None:
    probes = replace(all_ok(), which=lambda name: None if name == tool else "/bin/x")
    code, out = run(probes, capsys)
    assert code == 1
    assert len(rows(out, "miss")) == 1
    assert rows(out, "miss")[0].split()[1] == tool
    assert "brew install ffmpeg" in out
    assert "1 required check fails." in out


def test_ollama_down_fails_and_skips_the_model_check(project, capsys) -> None:
    code, out = run(replace(all_ok(), ollama_models=down), capsys)
    assert code == 1
    assert len(rows(out, "miss")) == 2
    assert "ollama serve" in out
    assert "2 required checks fail." in out


def test_a_model_that_is_not_pulled_fails_with_the_pull_command(project, capsys) -> None:
    code, out = run(replace(all_ok(), ollama_models=lambda: ["other:2"]), capsys)
    assert code == 1
    assert f"ollama pull {MODEL}" in out


def context_row(out: str) -> str:
    return next(line for line in out.splitlines() if "ollama_num_ctx" in line)


def test_the_context_size_shows_with_the_limit_of_the_model(project, capsys) -> None:
    _, out = run(all_ok(), capsys)
    assert context_row(out).startswith("ok ")
    assert "32768 tokens" in context_row(out) and "262144" in context_row(out)


def test_a_context_size_over_the_limit_of_the_model_fails(project, capsys) -> None:
    code, out = run(replace(all_ok(), model_context=lambda name: 8192), capsys)
    assert code == 1
    assert context_row(out).startswith("miss ")
    assert "8192" in context_row(out)
    assert "Fix: Set ollama_num_ctx to 8192 or less in reel2spec.toml" in out


def broken(name: str) -> int:
    raise ConnectionError("no server")


@pytest.mark.parametrize(
    "change", [{"ollama_models": down}, {"model_context": broken}, {"model_context": lambda n: 0}]
)
def test_the_context_size_shows_when_the_limit_is_not_known(project, capsys, change) -> None:
    _, out = run(replace(all_ok(), **change), capsys)
    assert context_row(out).startswith("ok ")
    assert "32768 tokens" in context_row(out)


def test_a_context_size_with_no_room_for_a_prompt_is_named(project, capsys) -> None:
    (project / "reel2spec.toml").write_text(model_lines(MODEL) + "ollama_num_ctx = 4096\n")
    code, out = run(all_ok(), capsys)
    assert code == 1
    assert "ollama_num_ctx" in rows(out, "miss")[0]


def test_a_model_with_no_tag_means_latest(project, capsys) -> None:
    (project / "reel2spec.toml").write_text(model_lines("tiny"))
    code, _ = run(replace(all_ok(), ollama_models=lambda: ["tiny:latest"]), capsys)
    assert code == 0


def test_the_log_folder_of_the_settings_is_checked(project, capsys) -> None:
    (project / "reel2spec.toml").write_text(model_lines(MODEL) + 'log_dir = "my/logs"\n')
    _, out = run(all_ok(), capsys)
    assert any("folder my/logs" in row for row in rows(out, "ok"))


def test_a_folder_that_cannot_be_written_fails(project, capsys) -> None:
    code, out = run(replace(all_ok(), writable=lambda path: path.name != "specs"), capsys)
    assert code == 1
    assert "specs" in rows(out, "miss")[0]


def test_key_shows_its_source_and_never_its_value(project, capsys, monkeypatch) -> None:
    from config.settings import key_source

    monkeypatch.setenv("OPENROUTER_API_KEY", "k-doc-5")
    code, out = run(replace(all_ok(), key_source=key_source), capsys)
    assert code == 0
    assert "k-doc-5" not in out
    assert any("OPENROUTER_API_KEY" in row and "environment" in row for row in rows(out, "ok"))


def test_cookies_file_found(project, capsys, monkeypatch) -> None:
    (project / "c.txt").write_text("x")
    monkeypatch.setenv("REEL2SPEC_COOKIES", "c.txt")
    code, out = run(all_ok(), capsys)
    assert code == 0
    assert any("cookies" in row for row in rows(out, "ok"))


def test_cookies_path_with_no_file_fails(project, capsys, monkeypatch) -> None:
    monkeypatch.setenv("REEL2SPEC_COOKIES", "gone.txt")
    code, out = run(all_ok(), capsys)
    assert code == 1
    assert "gone.txt" in rows(out, "miss")[0]


def test_bad_settings_file_fails_with_one_line(project, capsys) -> None:
    (project / "reel2spec.toml").write_text("bogus = 1\n")
    code, out = run(all_ok(), capsys)
    assert code == 1
    assert rows(out, "miss")[0].split()[1] == "settings"


@pytest.mark.parametrize(
    ("text", "name"),
    [(model_lines(MODEL) + "max_frames = 0\n", "max_frames"), ("bogus = 1\n", "bogus")],
)
def test_bad_settings_name_the_wrong_setting(project, capsys, text: str, name: str) -> None:
    (project / "reel2spec.toml").write_text(text)
    code, out = run(all_ok(), capsys)
    assert code == 1
    assert name in rows(out, "miss")[0]


def test_real_writable_probe(tmp_path: Path) -> None:
    from cli.doctor import can_write

    assert can_write(tmp_path / "new" / "deeper") is True
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        assert can_write(locked / "child") is False
    finally:
        locked.chmod(0o700)


def other_service() -> list[str]:
    raise ValueError("Expecting value: line 1 column 1")


def test_another_service_on_the_ollama_port_fails_as_ollama_down(project, capsys) -> None:
    code, out = run(replace(all_ok(), ollama_models=other_service), capsys)
    assert code == 1
    assert len(rows(out, "miss")) == 2
    assert "ollama serve" in out
