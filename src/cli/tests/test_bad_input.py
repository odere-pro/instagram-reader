from pathlib import Path

import pytest

from cli.doctor import remote_host
from cli.errors import MissingCookies
from cli.fakes import Recorder
from cli.main import main
from config.fakes import FAKE_MODEL_LINES

pytestmark = pytest.mark.req("RS-19")


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reel2spec.toml").write_text(FAKE_MODEL_LINES)
    return tmp_path


def test_a_cookies_file_in_a_locked_folder_gives_a_cause(project, capsys, monkeypatch) -> None:
    is_file = Path.is_file

    def locked(path: Path) -> bool:
        if path.name == "c.txt":
            raise PermissionError(13, "Permission denied", str(path))
        return is_file(path)

    monkeypatch.setattr(Path, "is_file", locked)
    recorder = Recorder()
    assert main(["abc123", "--cookies", "locked/c.txt"], recorder.steps()) == 3
    assert "Cause: No cookies file at locked/c.txt" in capsys.readouterr().err
    assert recorder.calls == []


@pytest.mark.req("RS-18")
def test_an_id_that_is_too_long_stops_before_any_work(project, capsys) -> None:
    recorder = Recorder()
    assert main(["abc123", "A" * 300, "ghi789"], recorder.steps()) == 3
    assert "Not a Reel ID or URL" in capsys.readouterr().err
    assert recorder.calls == []


@pytest.mark.parametrize("value", ["n=SYNTHETIC-VALUE", "a; SYNTHETIC-VALUE", "SYNTHETIC-VALUE"])
def test_a_cookie_value_in_place_of_a_path_is_never_shown(
    project, capsys, monkeypatch, value
) -> None:
    monkeypatch.setenv("REEL2SPEC_COOKIES", value)
    assert main(["abc123"], Recorder().steps()) == 3
    assert "SYNTHETIC" not in capsys.readouterr().err
    assert "SYNTHETIC" not in str(MissingCookies(Path(value)))


@pytest.mark.parametrize("path", ["gone.txt", "~/gone", "/a/b/cookies"])
def test_a_real_path_is_shown(path: str) -> None:
    assert str(MissingCookies(Path(path))) == f"No cookies file at {path}"


@pytest.mark.req("RS-20")
@pytest.mark.parametrize(
    ("host", "shown"),
    [
        ("", ""),
        ("127.0.0.1:11434", ""),
        ("localhost", ""),
        ("http://localhost:11434", ""),
        ("http://example.invalid:9", "example.invalid"),
        ("example.invalid", "example.invalid"),
    ],
)
def test_the_doctor_names_a_model_host_outside_the_machine(host: str, shown: str) -> None:
    assert remote_host({"OLLAMA_HOST": host}) == shown
