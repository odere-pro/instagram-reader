import os
import sys
from pathlib import Path

EVALKIT = Path(
    os.environ.get(
        "EVALKIT",
        Path.home() / ".claude/plugins/cache/agentic-dev-kit/eval-kit/0.4.0/src",
    )
)
if EVALKIT.is_dir() and str(EVALKIT) not in sys.path:
    sys.path.append(str(EVALKIT))

import pytest  # noqa: E402

from config import settings as config  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_key_or_env_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / "absent.env")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("REEL2SPEC_COOKIES", raising=False)
