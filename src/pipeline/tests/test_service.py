import json
from pathlib import Path

import pytest

from config.fakes import fake_settings
from config.settings import Settings
from gateway.llm import Recorded
from kernel.models import (
    SCHEMA_VERSION,
    SpecFile,
)
from pipeline.fakes import URL, Base, Events, make_steps
from pipeline.service import FALLBACK_NOTE, Reporter, fallback_text, run
from spec.prompt import PROMPT_VERSION

pytestmark = pytest.mark.req("RS-24")

SRC = Path(__file__).resolve().parent.parent.parent


@pytest.fixture
def settings(tmp_path) -> Settings:
    return fake_settings(specs_dir=tmp_path / "specs", work_dir=tmp_path / "work")


@pytest.fixture
def run_dir(tmp_path) -> Path:
    folder = tmp_path / "run"
    folder.mkdir()
    return folder


def test_run_writes_the_spec_files_and_returns_the_markdown_path(settings, run_dir) -> None:
    calls: list[str] = []
    path = run(URL, settings, run_dir, Recorded(Base()), Events(), steps=make_steps(calls))
    specs = settings.specs_dir
    assert path == specs / "abc123.md"
    assert sorted(item.name for item in specs.iterdir()) == [
        "abc123.evidence.txt",
        "abc123.json",
        "abc123.md",
        "schema.json",
    ]
    data = json.loads((specs / "abc123.json").read_text())
    assert list(data) == ["schema_version", "meta", "spec", "visuals", "findings"]
    assert data["schema_version"] == SCHEMA_VERSION
    assert data["meta"]["prompt_version"] == PROMPT_VERSION == "spec-v22"
    assert data["meta"]["duration_s"] == 14.4
    assert data["findings"][:2] == ["dropped one", "finding one"]
    assert SpecFile.model_validate_json((specs / "abc123.json").read_text())
    assert (specs / "abc123.evidence.txt").read_text() == "<evidence>\n</evidence>"


def test_run_calls_the_steps_in_order(settings, run_dir) -> None:
    calls: list[str] = []
    run(URL, settings, run_dir, Recorded(Base()), Events(), steps=make_steps(calls))
    assert calls == [
        "fetch_reel",
        "extract_audio",
        "extract_frames",
        "transcribe",
        "read_frames",
        "describe_frames",
        "build_evidence",
        "infographic_frames",
        "draw_visuals",
        "extract_spec",
        "ground_spec",
        "check_spec",
        "render_markdown",
    ]


def test_run_reports_seven_steps(settings, run_dir) -> None:
    events = Events()
    run(URL, settings, run_dir, Recorded(Base()), events, steps=make_steps([]))
    assert [title for kind, title in events.events if kind == "start"] == [
        "Fetch the Reel",
        "Extract the audio and the frames",
        "Transcribe the speech",
        "Read the on-screen text",
        "Describe the frames",
        "Redraw the infographics",
        "Write the spec",
    ]
    assert [kind for kind, _ in events.events].count("finish") == 7
    assert events.events[0] == ("start", "Fetch the Reel")
    assert events.events[1] == ("finish", "abc123, 14 s of video")


def test_include_comments_reaches_the_evidence(settings, run_dir) -> None:
    seen: list[bool] = []
    steps = make_steps([], seen)
    run(URL, settings, run_dir, Recorded(Base()), Events(), include_comments=False, steps=steps)
    assert seen == [False]


def test_a_fallback_adds_a_finding(settings, run_dir) -> None:
    provider = Recorded(Base())
    run(URL, settings, run_dir, provider, Events(), steps=make_steps([]))
    data = json.loads((settings.specs_dir / "abc123.json").read_text())
    assert f"{FALLBACK_NOTE}: {fallback_text(provider)}" in data["findings"]
    assert data["meta"]["degraded"] is True


def test_a_reporter_is_a_protocol() -> None:
    events = Events()
    reporter: Reporter = events
    reporter.start("x")
    reporter.finish("y")
    assert events.events == [("start", "x"), ("finish", "y")]


def imports_of(path: Path) -> list[str]:
    return [
        line.split()[1]
        for line in path.read_text().splitlines()
        if line.startswith(("from ", "import "))
    ]


def test_pipeline_imports_no_cli_module() -> None:
    names = [name for path in (SRC / "pipeline").rglob("*.py") for name in imports_of(path)]
    assert not [name for name in names if name.split(".")[0] == "cli"]


def test_only_cli_imports_pipeline() -> None:
    users = sorted(
        {
            path.relative_to(SRC).parts[0]
            for path in SRC.rglob("*.py")
            for name in imports_of(path)
            if name.split(".")[0] == "pipeline"
        }
    )
    assert users == ["cli", "pipeline"]
