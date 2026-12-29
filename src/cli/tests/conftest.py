import pytest

from config.fakes import FAKE_MODEL_LINES


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("REEL2SPEC_COOKIES", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    (tmp_path / "reel2spec.toml").write_text(
        FAKE_MODEL_LINES + 'work_dir = "work"\nspecs_dir = "specs"\n'
    )
    (tmp_path / "work").mkdir()
    return tmp_path
