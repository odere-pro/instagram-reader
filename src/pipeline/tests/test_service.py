import json
from dataclasses import replace
from pathlib import Path

import pytest

from config.fakes import fake_settings
from config.settings import Settings
from gateway.llm import LlmResult, Recorded
from kernel.models import (
    SCHEMA_VERSION,
    Drawing,
    Evidence,
    Insight,
    OcrLine,
    ReelInfo,
    Segment,
    Spec,
    SpecFile,
    TierItem,
    Transcript,
    Visual,
)
from pipeline.service import FALLBACK_NOTE, Reporter, Steps, fallback_text, run
from spec.prompt import PROMPT_VERSION
from visuals.prompt import VISUAL_PROMPT_VERSION

pytestmark = pytest.mark.req("RS-24")

SRC = Path(__file__).resolve().parent.parent.parent
URL = "https://www.instagram.com/reel/abc123/"
SPEC = Spec.model_validate(
    {
        "one_line_summary": "A short test reel.",
        "caveat": "",
        "problem": "Problem.",
        "solution": "Solution.",
        "proof": "none",
        "proof_note": "",
        "terms": [],
        "prerequisites": [],
        "steps": [],
        "expected_result": "",
        "flow": [],
        "links": [],
        "examples": [],
        "comment_notes": [],
        "testable_now": False,
        "blocker": "",
        "facts": [],
        "insights": [],
        "language": "en",
        "content_type": "other",
        "ad_disclosed": None,
        "entities": [],
        "claims": [],
        "research_questions": [],
        "data_to_collect": [],
        "ambiguities": [],
        "next_actions": [],
    }
)


class Events:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def start(self, title: str) -> None:
        self.events.append(("start", title))

    def finish(self, detail: str) -> None:
        self.events.append(("finish", detail))


class Base:
    def complete(self, prompt, schema=None, images=()):
        return LlmResult("x", "m1", 1, 1, 1, degraded=True)


class FakeSteps:
    def __init__(self, calls: list[str], include: list[bool] | None) -> None:
        self.calls = calls
        self.include = include
        self.texts: dict[int, str] = {}
        self.visuals: list[Visual] = []

    def fetch_reel(self, url, settings, work_dir, downloader=None):
        self.calls.append("fetch_reel")
        video = work_dir / "video.mp4"
        video.write_bytes(b"x")
        info = ReelInfo(
            id="abc123",
            url=url,
            caption="cap",
            hashtags=[],
            author_name="A",
            author_handle="a",
            upload_date="20240101",
            duration_s=0.0,
            comments=[],
        )
        return info, video

    def extract_audio(self, video, out_dir):
        self.calls.append("extract_audio")
        return out_dir / "a.wav"

    def extract_frames(self, video, out_dir, max_frames):
        self.calls.append("extract_frames")
        return [out_dir / "f1.jpg", out_dir / "f2.jpg"]

    def transcribe(self, audio, settings, model_factory=None):
        self.calls.append("transcribe")
        return Transcript(language="en", segments=[Segment(start_s=0, end_s=1, text="hi")])

    def read_frames(self, frames, engine=None, is_card=None):
        self.calls.append("read_frames")
        return [OcrLine(frame=1, text="x", score=0.9)]

    def describe_frames(self, frames, provider, max_images=8):
        self.calls.append("describe_frames")
        return ["n1", "n2"]

    def build_evidence(
        self, info, transcript, ocr_lines, frame_notes, include_comments=True, frame_numbers=None
    ):
        self.calls.append("build_evidence")
        if self.include is not None:
            self.include.append(include_comments)
        return Evidence(text="<evidence>\n</evidence>", tags=["[CAPTION]"])

    def infographic_frames(self, frames, engine=None, is_card=None):
        self.calls.append("infographic_frames")
        self.is_card = is_card
        return self.texts

    def draw_visuals(self, frames, texts, evidence, provider):
        self.calls.append("draw_visuals")
        return self.visuals, ["a drawing note"] if self.visuals else []

    def extract_spec(self, evidence, provider):
        self.calls.append("extract_spec")
        provider.complete("p")
        return SPEC

    def ground_spec(self, spec, evidence):
        self.calls.append("ground_spec")
        return spec, ["dropped one"]

    def check_spec(self, spec, evidence):
        self.calls.append("check_spec")
        return ["finding one"]

    def render_markdown(self, spec, info, stats, findings, visuals=()):
        self.calls.append("render_markdown")
        return "# md\n" + "\n".join(findings)


def make_steps(calls: list[str], include: list[bool] | None = None) -> Steps:
    return steps_of(FakeSteps(calls, include))


def steps_of(fake: FakeSteps) -> Steps:
    return Steps(
        fetch_reel=fake.fetch_reel,
        extract_audio=fake.extract_audio,
        extract_frames=fake.extract_frames,
        transcribe=fake.transcribe,
        read_frames=fake.read_frames,
        describe_frames=fake.describe_frames,
        build_evidence=fake.build_evidence,
        infographic_frames=fake.infographic_frames,
        draw_visuals=fake.draw_visuals,
        extract_spec=fake.extract_spec,
        ground_spec=fake.ground_spec,
        check_spec=fake.check_spec,
        render_markdown=fake.render_markdown,
        probe_duration=lambda video: 14.4,
    )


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


RANKING = Insight(
    kind="comparison", point="Speed", details=["S tier: A", "B tier: B"], source_tag="[OCR f2]"
)
TIERS = Drawing(
    kind="tier_list",
    title="Models",
    tiers=[TierItem(tier="S", item="A", reason=""), TierItem(tier="B", item="B", reason="")],
)


@pytest.mark.req("RS-36")
def test_an_infographic_gives_a_screenshot_next_to_the_spec(settings, run_dir) -> None:
    fake = FakeSteps([], None)
    fake.texts = {2: "S A"}
    fake.visuals = [Visual(frame=2, image="", drawing=TIERS)]
    (run_dir / "f2.jpg").write_bytes(b"new picture")
    folder = settings.specs_dir / "abc123"
    folder.mkdir(parents=True)
    (folder / "frame_009.jpg").write_bytes(b"old picture")
    (folder / "notes.txt").write_text("mine")
    ranked = SPEC.model_copy(update={"insights": [RANKING]})
    steps = replace(
        steps_of(fake),
        extract_spec=lambda evidence, provider: ranked,
        check_spec=lambda spec, evidence: [] if spec.insights else ["No insight"],
    )
    run(URL, settings, run_dir, Recorded(Base()), Events(), steps=steps)
    assert sorted(item.name for item in folder.iterdir()) == ["frame_002.jpg", "notes.txt"]
    assert (folder / "frame_002.jpg").read_bytes() == b"new picture"
    made = SpecFile.model_validate_json((settings.specs_dir / "abc123.json").read_text())
    assert made.visuals == [Visual(frame=2, image="abc123/frame_002.jpg", drawing=TIERS)]
    assert made.spec.insights == []
    assert "a drawing note" in made.findings
    assert "No insight" not in made.findings
    assert made.meta.visual_prompt_version == VISUAL_PROMPT_VERSION


@pytest.mark.req("RS-36")
def test_the_choice_of_infographics_knows_a_call_of_the_author(settings, run_dir) -> None:
    fake = FakeSteps([], None)
    run(URL, settings, run_dir, Recorded(Base()), Events(), steps=steps_of(fake))
    assert fake.is_card("Comment KIT or tap the link in my profile")
    assert not fake.is_card("Policy Gate")


@pytest.mark.req("RS-04")
def test_a_reel_with_no_sound_track_gives_a_spec_with_no_speech_step(settings, run_dir) -> None:
    calls: list[str] = []
    fake = FakeSteps(calls, None)
    events = Events()
    steps = replace(steps_of(fake), extract_audio=lambda video, out_dir: None)
    path = run(URL, settings, run_dir, Recorded(Base()), events, steps=steps)
    assert path.is_file()
    assert "transcribe" not in calls
    assert ("finish", "no sound track") in events.events


@pytest.mark.req("RS-05")
def test_a_sound_track_with_no_speech_shows_no_empty_language(settings, run_dir) -> None:
    events = Events()
    silent = Transcript(language="", segments=[])
    steps = replace(steps_of(FakeSteps([], None)), transcribe=lambda audio, settings: silent)
    run(URL, settings, run_dir, Recorded(Base()), events, steps=steps)
    assert ("finish", "0 segments, no speech") in events.events


@pytest.mark.req("RS-07")
def test_a_reel_with_no_sound_track_has_no_language_line() -> None:
    from evidence.pack import build_evidence
    from pipeline.service import SILENT

    info = ReelInfo(
        id="abc",
        url=URL,
        caption="cap",
        hashtags=[],
        author_name="",
        author_handle="",
        upload_date="",
        duration_s=1.0,
        comments=[],
    )
    assert build_evidence(info, SILENT, [], []).tags == ["[CAPTION]"]
