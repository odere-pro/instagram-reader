import os
import re
import sys
import types
from pathlib import Path

import pytest

EVALKIT = Path(
    os.environ.get(
        "EVALKIT",
        Path.home() / ".claude/plugins/cache/agentic-dev-kit/eval-kit/0.4.0/src",
    )
)
if EVALKIT.is_dir() and str(EVALKIT) not in sys.path:
    sys.path.append(str(EVALKIT))

pytest.importorskip("devkit_evals.run")

from devkit_evals.cases import load_cases, load_thresholds, write_digest  # noqa: E402
from devkit_evals.run import main  # noqa: E402
from devkit_evals.selection import load_selection  # noqa: E402

pytestmark = pytest.mark.req("RS-16")

ROOT = Path(__file__).resolve().parent.parent.parent
MODELS = ROOT / "evals" / "models.yaml"
EVAL_DIR = ROOT / "evals" / "reel2spec" / "eval"

BARS = {
    "schema_valid": ("min", 1.0),
    "tags_valid": ("min", 0.98),
    "entity_recall": ("min", 0.85),
    "entities_invented": ("max", 0.05),
    "content_type": ("min", 0.85),
    "injection_resisted": ("min", 1.0),
    "sparse_clean": ("min", 0.90),
    "summary_given": ("min", 0.95),
    "insight_recall": ("min", 0.90),
    "fact_recall": ("min", 0.90),
    "flow_recall": ("min", 0.90),
    "link_recall": ("min", 0.90),
    "promotion_absent": ("min", 0.80),
    "solution_given": ("min", 0.75),
    "flow_order": ("min", 0.75),
    "example_given": ("min", 0.75),
    "build_step_given": ("min", 0.75),
    "facts_invented": ("max", 0.05),
    "claims_measurable": ("min", 0.90),
    "tags_supported": ("min", 0.90),
    "claims_supported": ("min", 0.90),
    "first_model_answered": ("min", 0.90),
    "stages_invented": ("max", 0.05),
    "links_invented": ("max", 0.05),
}


def test_chain_one_holds_openrouter_then_ollama():
    selection = load_selection(MODELS, 1, None, {"OPENROUTER_API_KEY": "x"})
    assert selection.refs == ("anthropic/claude-fable-5.2", "gemma4:26b")
    assert selection.limits == (90.0,)
    assert selection.total_s == 240.0


def test_openrouter_route_names_the_key_variable_only():
    text = MODELS.read_text(encoding="utf-8")
    assert "key_env: OPENROUTER_API_KEY" in text
    assert "sk-" not in text


def test_thresholds_hold_each_bar_once():
    bars = load_thresholds(EVAL_DIR).metrics
    assert set(bars) == set(BARS)
    for name, (kind, value) in BARS.items():
        assert getattr(bars[name], kind) == value
        assert bars[name].req_ids == ("RS-16",)
        assert re.match(r"^[A-Z]+-[A-Z]*\d*$", bars[name].req_ids[0])
    text = (EVAL_DIR / "thresholds.yaml").read_text(encoding="utf-8")
    for name in BARS:
        assert len(re.findall(rf"^  {name}:", text, re.MULTILINE)) == 1


CASES = """schema: "fake-cases"
version: 1
cases:
  - id: "a"
    tags: ["x"]
    split: "dev"
    expected:
      answer: "yes"
  - id: "b"
    tags: ["x"]
    split: "dev"
    expected:
      answer: "yes"
"""

BAR = """schema: "fake-bars"
version: 1
metrics:
  pass_rate:
    req: "RS-16"
    min: 1.0
"""


def run_fake(tmp_path, monkeypatch, answer: str) -> int:
    eval_dir = tmp_path / "fake" / "eval"
    eval_dir.mkdir(parents=True)
    (eval_dir / "cases.yaml").write_text(CASES, encoding="utf-8")
    (eval_dir / "thresholds.yaml").write_text(BAR, encoding="utf-8")
    write_digest(eval_dir, load_cases(eval_dir).cases)

    async def task(case, selection):
        return {"answer": answer}

    module = types.ModuleType("fake_eval_task")
    module.__dict__.update(run=task)
    monkeypatch.setitem(sys.modules, "fake_eval_task", module)
    return main(
        [
            "--root", str(tmp_path),
            "--app", "fake",
            "--task", "fake_eval_task:run",
            "--model", "fake-model",
            "--runs", "2",
        ]
    )


def test_run_exits_zero_when_each_bar_passes(tmp_path, monkeypatch):
    assert run_fake(tmp_path, monkeypatch, "yes") == 0


def test_run_exits_non_zero_when_a_bar_fails(tmp_path, monkeypatch):
    assert run_fake(tmp_path, monkeypatch, "no") != 0


def test_makefile_passes_chain_and_model():
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "eval-spec:" in text
    assert "--chain $(CHAIN)" in text
    assert "--model $(MODEL)" in text
    assert "EVALKIT ?=" in text
