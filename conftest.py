import pytest

from config import settings as config


@pytest.fixture(autouse=True)
def no_real_key_or_env_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / "absent.env")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("REEL2SPEC_COOKIES", raising=False)
