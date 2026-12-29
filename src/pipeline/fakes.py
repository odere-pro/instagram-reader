from gateway.llm import LlmResult
from kernel.models import (
    Evidence,
    OcrLine,
    ReelInfo,
    Segment,
    Spec,
    Transcript,
    Visual,
)
from pipeline.service import Steps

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
        self.drawn = texts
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
