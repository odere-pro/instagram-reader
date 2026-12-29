from datetime import UTC, datetime
from pathlib import Path

from kernel.models import (
    Evidence,
    OcrLine,
    ReelInfo,
    Segment,
    Spec,
    Transcript,
)
from pipeline.service import Steps

SPEC = Spec(
    one_line_summary="A short test reel.",
    caveat="",
    problem="Problem.",
    solution="Solution.",
    proof="none",
    proof_note="",
    terms=[],
    prerequisites=[],
    steps=[],
    expected_result="",
    flow=[],
    links=[],
    examples=[],
    comment_notes=[],
    testable_now=False,
    blocker="",
    facts=[],
    insights=[],
    language="en",
    content_type="other",
    ad_disclosed=None,
    entities=[],
    claims=[],
    research_questions=[],
    data_to_collect=[],
    ambiguities=[],
    next_actions=[],
)


class Recorder:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.run_dirs: list[Path] = []
        self.settings = None
        self.openrouter = None
        self.urls: list[str] = []
        self.include_comments = None
        self.stats = None
        self.frame_numbers = None
        self.info = None
        self.duration_s = 3.0

    def fetch_reel(self, url, settings, work_dir, downloader=None):
        self.calls.append("fetch_reel")
        self.urls.append(url)
        self.settings = settings
        self.run_dirs.append(work_dir)
        video = work_dir / "video.mp4"
        video.write_bytes(b"x")
        info = ReelInfo(
            id=url.rstrip("/").rsplit("/", 1)[-1],
            url=url,
            caption="cap",
            hashtags=[],
            author_name="A",
            author_handle="a",
            upload_date="20240101",
            duration_s=self.duration_s,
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
        self.include_comments = include_comments
        self.frame_numbers = frame_numbers
        return Evidence(text="<evidence>\n</evidence>", tags=["[CAPTION]"], promotion_dropped=2)

    def infographic_frames(self, frames, engine=None, is_card=None):
        self.calls.append("infographic_frames")
        return {}

    def draw_visuals(self, frames, texts, evidence, provider):
        self.calls.append("draw_visuals")
        return [], []

    def extract_spec(self, evidence, provider):
        self.calls.append("extract_spec")
        return SPEC

    def ground_spec(self, spec, evidence):
        self.calls.append("ground_spec")
        return spec, ["dropped one"]

    def check_spec(self, spec, evidence):
        self.calls.append("check_spec")
        return ["finding one"]

    def probe_duration(self, video):
        return 14.4

    def render_markdown(self, spec, info, stats, findings, visuals=()):
        self.calls.append("render_markdown")
        self.info = info
        self.stats = dict(stats)
        return "# md\n" + "\n".join(findings)

    def build_provider(self, settings, openrouter=False):
        self.openrouter = openrouter
        return object()

    def steps(self) -> Steps:
        return Steps(
            fetch_reel=self.fetch_reel,
            extract_audio=self.extract_audio,
            extract_frames=self.extract_frames,
            transcribe=self.transcribe,
            read_frames=self.read_frames,
            describe_frames=self.describe_frames,
            build_evidence=self.build_evidence,
            infographic_frames=self.infographic_frames,
            draw_visuals=self.draw_visuals,
            extract_spec=self.extract_spec,
            ground_spec=self.ground_spec,
            check_spec=self.check_spec,
            render_markdown=self.render_markdown,
            build_provider=self.build_provider,
            probe_duration=self.probe_duration,
        )


URL = "https://www.instagram.com/reel/abc123/"


def boom(*args, **kwargs):
    raise RuntimeError("boom")


FIXED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
LOG_PATH = "out/logs/20260102T030405Z-abc123.log"
SECOND = "https://www.instagram.com/reel/def456/"
THIRD = "https://www.instagram.com/reel/ghi789/"
STEP_TITLES = (
    "Fetch the Reel",
    "Extract the audio and the frames",
    "Transcribe the speech",
    "Read the on-screen text",
    "Describe the frames",
    "Redraw the infographics",
    "Write the spec",
)


def fixed() -> datetime:
    return FIXED


def raising(error: Exception):
    def step(*args, **kwargs):
        raise error

    return step


def failing_fetch_for(rec: Recorder, reel: str, error: Exception):
    good = rec.steps().fetch_reel

    def fetch_reel(url, settings, work_dir, downloader=None):
        if reel in url:
            rec.run_dirs.append(work_dir)
            raise error
        return good(url, settings, work_dir, downloader)

    return fetch_reel
