import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from config.fakes import fake_settings
from fetch.fakes import FakeDownloader
from gateway.llm import LlmResult, Recorded
from kernel.models import Drawing, Evidence, Insight, SpecFile, TierItem
from pipeline.service import Steps, build_evidence, run
from spec.fakes import ent, make_spec
from spec.tags import source_tags

pytestmark = pytest.mark.req("RS-24")

URL = "https://www.instagram.com/reel/abc123/"
RANKING = ["Local models", "S", "Elm 4", "A", "Oak 7"]
SETUP = ["Run Elm 4 with 8 GB", "Install C#", "Follow me for more"]
CARD = ["Get the full set", "Comment the word KIT below"]
SCREENS = [RANKING] * 8 + [SETUP] * 8 + [CARD] * 4
CARD_FRAMES = set(range(17, 21))
SPEECH = ["The S tier holds Elm 4.", "The A tier holds Oak 7."]
NOTE = "A slide with two models. Follow me for more."
TIERS = Drawing(
    kind="tier_list",
    title="Local models",
    tiers=[
        TierItem(tier="S", item="Elm 4", reason=""),
        TierItem(tier="A", item="Oak 7", reason=""),
    ],
)
SPEC = make_spec(
    entities=[ent(type="product", name="Elm 4", source_tag="[OCR f1]", confidence="high")],
    claims=[],
    insights=[
        Insight(
            kind="mapping",
            point="Model ranks",
            details=["S: Elm 4", "A: Oak 7", "B: Birch 9"],
            source_tag="[OCR f77]",
        ),
        Insight(
            kind="mapping",
            point="Setup",
            details=["8 GB", "Maple 3"],
            source_tag="[OCR f9]",
        ),
    ],
)
ANSWERS = {
    "Drawing": TIERS.model_dump_json(),
    "Spec": SPEC.model_dump_json(),
    "NameKind": '{"kind": "none"}',
    "CommentAnswer": '{"comment_notes": []}',
}


class Model:
    def __init__(self) -> None:
        self.described: list[int] = []

    def complete(self, prompt, schema=None, images=()):
        if schema is None:
            self.described += [number_of(image) for image in images]
        text = NOTE if schema is None else ANSWERS[schema["title"]]
        return LlmResult(text, "fake-model", 1, 1, 1)


class Clip:
    def run(self, args):
        target = Path(args[-1])
        if target.name.startswith("frame_"):
            for number in range(1, len(SCREENS) + 1):
                (target.parent / f"frame_{number:03d}.jpg").write_bytes(b"picture")
        elif target.suffix == ".wav":
            target.write_bytes(b"sound")
        stdout = "20.0" if args[0] == "ffprobe" else ""
        return subprocess.CompletedProcess(args, 0, stdout, "")


class Listener:
    def transcribe(self, path, vad_filter):
        assert Path(path).read_bytes() == b"sound"
        heard = [
            SimpleNamespace(start=5.0 * n, end=5.0 * n + 4, text=text)
            for n, text in enumerate(SPEECH)
        ]
        return heard, SimpleNamespace(language="en")


class Quiet:
    def start(self, title: str) -> None:
        return None

    def finish(self, detail: str) -> None:
        return None


def number_of(image) -> int:
    return int(Path(image).stem.split("_")[1])


def read_screen(path: str):
    cells = [
        ([[0, 40 * n], [90, 40 * n], [90, 40 * n + 20], [0, 40 * n + 20]], text, 0.9)
        for n, text in enumerate(SCREENS[number_of(path) - 1])
    ]
    return cells, None


@pytest.fixture
def made(tmp_path, monkeypatch) -> SimpleNamespace:
    video = tmp_path / "abc123.mp4"
    raw = {
        "id": "abc123",
        "description": "Two local models #models",
        "uploader": "Test Author",
        "channel": "testauthor",
        "upload_date": "20260101",
        "comments": [{"text": "It runs on 8 GB"}],
        "requested_downloads": [{"filepath": str(video)}],
    }
    monkeypatch.setattr("fetch.download.YtDlpDownloader", lambda options: FakeDownloader(raw))
    monkeypatch.setattr("media.ffmpeg.SubprocessRunner", Clip)
    monkeypatch.setattr("transcribe.whisper.default_factory", lambda name, kind: Listener())
    reads: list[int] = []

    def counted(path: str):
        reads.append(number_of(path))
        return read_screen(path)

    monkeypatch.setattr("ocr.read.default_engine", lambda: counted)
    monkeypatch.setattr("ocr.scenes.default_engine", lambda: read_screen)
    model = Model()
    settings = fake_settings(specs_dir=tmp_path / "specs", work_dir=tmp_path / "work")
    packs: list[Evidence] = []

    def kept_evidence(*args, **kwargs) -> Evidence:
        packs.append(build_evidence(*args, **kwargs))
        return packs[-1]

    steps = Steps(build_evidence=kept_evidence)
    path = run(URL, settings, tmp_path / "run", Recorded(model), Quiet(), steps=steps)
    made = SpecFile.model_validate_json(path.with_suffix(".json").read_text())
    proof = path.with_suffix(".evidence.txt").read_text().splitlines()
    pack = packs[0].text.splitlines()
    return SimpleNamespace(
        path=path, file=made, pack=pack, proof=proof, model=model, reads=reads
    )


def test_the_real_steps_turn_a_reel_into_a_spec(made) -> None:
    assert "Elm 4" in made.path.read_text()
    assert made.file.meta.duration_s == 20.0
    assert made.file.meta.models == ["fake-model"]
    assert (made.file.meta.segments, made.file.meta.frames) == (2, 20)
    assert [entity.name for entity in made.file.spec.entities] == ["Elm 4"]
    assert [visual.drawing for visual in made.file.visuals] == [TIERS]
    assert "[ASR 00:05] The A tier holds Oak 7." in made.pack
    assert "[COMMENT 1] It runs on 8 GB" in made.pack
    assert json.loads((made.path.parent / "schema.json").read_text())["title"] == "SpecFile"


@pytest.mark.req("RS-12")
def test_the_saved_evidence_holds_only_the_lines_that_the_spec_cites(made) -> None:
    cited = "".join(tag.upper() for tag in source_tags(made.file.spec))
    tags = {line.split("] ")[0] + "]" for line in made.proof[1:-1]}
    assert set(made.proof) < set(made.pack)
    assert tags - {"[LANG]"} and all(tag.upper() in cited for tag in tags - {"[LANG]"})
    assert "[ASR 00:05] The A tier holds Oak 7." not in made.proof


@pytest.mark.req("RS-07")
def test_the_vision_model_gets_no_frame_of_the_end_card(made) -> None:
    assert made.model.described
    assert not CARD_FRAMES & set(made.model.described)


@pytest.mark.req("RS-07")
def test_only_the_last_quarter_of_the_frames_is_read_again_for_the_end_card(made) -> None:
    again = [number for number in set(made.reads) if made.reads.count(number) > 1]
    assert sorted(again) == list(range(16, 21))
    assert max(map(made.reads.count, made.reads)) == 2


@pytest.mark.req("RS-07")
def test_the_pack_holds_no_call_of_the_author(made) -> None:
    text = "\n".join(made.pack)
    assert "Follow me" not in text
    assert "KIT" not in text
    assert "A slide with two models." in text


@pytest.mark.req("RS-12")
def test_the_counts_name_the_lines_of_the_pack(made) -> None:
    rows = [line for line in made.pack if line.startswith("[OCR ")]
    assert made.file.meta.ocr_lines == len(rows) == 5
    assert made.file.meta.ocr_unique_lines == 5


@pytest.mark.req("RS-36")
def test_a_finding_names_no_insight_that_the_tier_table_replaced(made) -> None:
    assert [insight.point for insight in made.file.spec.insights] == ["Setup"]
    named = [finding for finding in made.file.findings if "Model ranks" in finding]
    assert named == ["Dropped the insight 'Model ranks': the tier table shows this ranking"]
    assert any("Maple 3" in finding for finding in made.file.findings)
