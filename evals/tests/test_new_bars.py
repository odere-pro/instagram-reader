import json
import sys
import types
from pathlib import Path

import pytest
import yaml

pytest.importorskip("devkit_evals.run")

from devkit_evals.cases import load_cases, write_digest
from devkit_evals.run import main

from evals.fakes import spec_json
from evals.generator import render_yaml
from evals.held_out import held_out_cases
from evals.support import Answer
from kernel.models import Spec

pytestmark = pytest.mark.req("RS-37")

BARS = Path(__file__).resolve().parent.parent / "reel2spec" / "eval" / "thresholds.yaml"
PRESS = held_out_cases()[0]


def answer(tag="[CAPTION]", claim="Arkelund ships the press in three colours.", first=True) -> str:
    entity = {"type": "product", "name": "Halden Press", "confidence": "high", "source_tag": tag}
    stated = {"claim": claim, "metric": "m", "how_to_verify": "v", "source_tag": "[CAPTION]"}
    spec = Spec.model_validate_json(spec_json([entity], [stated]))
    return Answer(spec=spec, raw_facts=[], first_model=first).model_dump_json()


def run_with(tmp_path, monkeypatch, bar: str, output: str) -> int:
    eval_dir = tmp_path / "one" / "eval"
    eval_dir.mkdir(parents=True)
    metrics = {bar: yaml.safe_load(BARS.read_text(encoding="utf-8"))["metrics"][bar]}
    bars = {"schema": "one-bar", "version": 1, "metrics": metrics}
    (eval_dir / "thresholds.yaml").write_text(json.dumps(bars), encoding="utf-8")
    (eval_dir / "cases.yaml").write_text(render_yaml([PRESS]), encoding="utf-8")
    write_digest(eval_dir, load_cases(eval_dir).cases)

    async def task(case):
        return output

    module = types.ModuleType("one_bar_task")
    module.__dict__.update(run=task)
    monkeypatch.setitem(sys.modules, "one_bar_task", module)
    given = ["--root", str(tmp_path), "--app", "one", "--task", "one_bar_task:run"]
    return main([*given, "--scorer", "evals.scorers:score", "--model", "fake", "--runs", "1"])


@pytest.mark.parametrize("bar", ["tags_supported", "claims_supported", "first_model_answered"])
def test_a_right_answer_passes_each_new_bar(tmp_path, monkeypatch, bar):
    assert run_with(tmp_path, monkeypatch, bar, answer()) == 0


@pytest.mark.parametrize(
    ("bar", "output"),
    [
        ("tags_supported", answer(tag="[LANG]")),
        ("claims_supported", answer(claim="Unicorns paint 900 purple castles.")),
        ("first_model_answered", answer(first=False)),
        ("tags_supported", "no JSON"),
        ("first_model_answered", ""),
    ],
)
def test_a_wrong_answer_fails_the_run(tmp_path, monkeypatch, bar, output):
    assert run_with(tmp_path, monkeypatch, bar, output) != 0
