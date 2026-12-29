import json
import subprocess
from dataclasses import replace

import pytest

from cli.fakes import (
    LOG_PATH,
    SPEC,
    STEP_TITLES,
    URL,
    Recorder,
    boom,
    failing_fetch_for,
    fixed,
    raising,
)
from cli.main import main
from fetch.download import LoginRequired
from gateway.ports import LlmResult
from kernel.models import (
    Evidence,
    OcrLine,
)

pytestmark = pytest.mark.req("RS-12")


def test_notes_of_dropped_items_come_before_the_other_findings(project):
    main([URL], Recorder().steps())
    text = (project / "specs" / "abc123.md").read_text()
    assert text.index("dropped one") < text.index("finding one")


def test_json_file_holds_version_meta_spec_and_findings(project):
    from kernel.models import SCHEMA_VERSION, SpecFile
    from spec.prompt import PROMPT_VERSION
    from vision.frames import FRAME_PROMPT_VERSION
    from visuals.prompt import VISUAL_PROMPT_VERSION

    main([URL], Recorder().steps())
    text = (project / "specs" / "abc123.json").read_text()
    data = json.loads(text)
    assert list(data) == ["schema_version", "meta", "spec", "visuals", "findings"]
    assert data["schema_version"] == SCHEMA_VERSION
    assert data["meta"] == {
        "id": "abc123",
        "url": URL,
        "author_name": "A",
        "author_handle": "a",
        "upload_date": "20240101",
        "duration_s": 3.0,
        "prompt_version": PROMPT_VERSION,
        "visual_prompt_version": VISUAL_PROMPT_VERSION,
        "frame_prompt_version": FRAME_PROMPT_VERSION,
        "written_by": "ai",
        "models": [],
        "degraded": False,
        "segments": 1,
        "frames": 2,
        "ocr_lines": 1,
        "ocr_unique_lines": 1,
        "ocr_frames": 0,
        "ocr_frames_cited": 0,
        "comments": 0,
        "comments_cited": 0,
        "subtitle_lines_dropped": 0,
        "promotion_lines_dropped": 2,
    }
    assert SpecFile.model_validate_json(text)


def test_schema_file_is_written_next_to_the_specs(project):
    from kernel.models import SpecFile

    main([URL], Recorder().steps())
    schema = json.loads((project / "specs" / "schema.json").read_text())
    assert schema == SpecFile.model_json_schema()


class OneModel:
    def complete(self, prompt, schema=None, images=()):
        from gateway.ports import LlmResult

        return LlmResult(
            text="x", model="m1", input_tokens=1, output_tokens=1, latency_ms=1, degraded=True
        )


def test_meta_names_the_models_and_the_fallback(project):
    rec = Recorder()

    def extract_spec(evidence, provider):
        provider.complete("p")
        provider.complete("p")
        return SPEC

    def build_provider(settings, openrouter=False):
        return OneModel()

    steps = replace(rec.steps(), extract_spec=extract_spec, build_provider=build_provider)
    main([URL], steps)
    data = json.loads((project / "specs" / "abc123.json").read_text())
    assert data["meta"]["models"] == ["m1"]
    assert data["meta"]["degraded"] is True
    assert rec.stats["models"] == "m1"
    assert "The fallback model answered: OpenRouter gave no answer" in data["findings"]


def test_subtitle_frames_stay_out_of_the_evidence(project):
    rec = Recorder()
    seen = {}

    def read_frames(frames, engine=None, is_card=None):
        return [OcrLine(frame=1, text="hi", score=0.9), OcrLine(frame=2, text="Qwen 4", score=0.9)]

    def build_evidence(
        info, transcript, ocr_lines, frame_notes, include_comments=True, frame_numbers=None
    ):
        seen["ocr"] = [line.text for line in ocr_lines]
        return Evidence(text="<evidence>\n</evidence>", tags=[])

    steps = replace(rec.steps(), read_frames=read_frames, build_evidence=build_evidence)
    main([URL], steps)
    assert seen["ocr"] == ["Qwen 4"]
    assert rec.stats["subtitle_lines_dropped"] == 1
    assert rec.stats["ocr_lines"] == 1


def test_an_end_card_stays_out_of_the_vision_step_and_the_evidence(project):
    rec = Recorder()
    seen = {}

    def extract_frames(video, out_dir, max_frames):
        return [out_dir / f"f{n}.jpg" for n in range(1, 5)]

    def read_frames(frames, engine=None, is_card=None):
        return [
            OcrLine(frame=1, text="Policy Gate", score=0.9),
            OcrLine(frame=4, text="Get the kit", score=0.9),
            OcrLine(frame=4, text="link in my profile", score=0.9),
        ]

    def describe_frames(frames, provider, max_images=8):
        seen["frames"] = [frame.name for frame in frames]
        return ["note"] * len(frames)

    def build_evidence(
        info, transcript, ocr_lines, frame_notes, include_comments=True, frame_numbers=None
    ):
        seen["ocr"] = [line.text for line in ocr_lines]
        return Evidence(text="<evidence>\n</evidence>", tags=[], promotion_dropped=1)

    steps = replace(
        rec.steps(),
        extract_frames=extract_frames,
        read_frames=read_frames,
        describe_frames=describe_frames,
        build_evidence=build_evidence,
    )
    main([URL], steps)
    assert seen["frames"] == ["f1.jpg", "f2.jpg", "f3.jpg"]
    assert seen["ocr"] == ["Policy Gate"]
    assert rec.stats["promotion_lines_dropped"] == 3


def test_stats_count_the_unique_on_screen_lines_and_the_cited_sources(project):
    from kernel.models import CommentNote, Entity

    rec = Recorder()
    steps = rec.steps()

    def read_frames(frames, engine=None, is_card=None):
        return [
            OcrLine(frame=1, text="Policy Gate", score=0.9),
            OcrLine(frame=2, text="policy  gate", score=0.9),
            OcrLine(frame=2, text="Verify", score=0.9),
        ]

    def build_evidence(
        info, transcript, ocr_lines, frame_notes, include_comments=True, frame_numbers=None
    ):
        return Evidence(
            text="<evidence>\n</evidence>",
            tags=["[OCR f1]", "[OCR f2]", "[COMMENT 1]", "[COMMENT 2]", "[COMMENT 3]"],
        )

    def ground_spec(spec, evidence):
        cited = spec.model_copy(
            update={
                "entities": [
                    Entity(
                        type="concept",
                        name="Policy Gate",
                        variants=[],
                        confidence="high",
                        source_tag="[OCR f2]",
                    )
                ],
                "comment_notes": [
                    CommentNote(kind="question", text="How?", source_tag="[COMMENT 3]")
                ],
            }
        )
        return cited, []

    steps = replace(
        steps, read_frames=read_frames, build_evidence=build_evidence, ground_spec=ground_spec
    )
    assert main([URL], steps) == 0
    assert rec.stats["ocr_lines"] == 3
    assert rec.stats["ocr_unique_lines"] == 2
    assert rec.stats["ocr_frames"] == 2
    assert rec.stats["ocr_frames_cited"] == 1
    assert rec.stats["comments"] == 3
    assert rec.stats["comments_cited"] == 1


def test_an_error_gives_the_step_the_cause_the_fix_and_the_log(project, capsys):
    rec = Recorder()
    code = main([URL], replace(rec.steps(), extract_spec=boom), now=fixed)
    err = capsys.readouterr().err
    assert code == 1
    assert "Traceback" not in err
    assert err.splitlines()[-5:] == [
        "[7/7] Write the spec ... failed",
        "reel2spec: the step 'Write the spec' failed.",
        "  Cause: RuntimeError: boom",
        "  Fix:   See the log, or run again with --verbose",
        f"  Log:   {LOG_PATH}",
    ]
    log = (project / LOG_PATH).read_text()
    assert "ERROR the step 'Write the spec' failed" in log
    assert "RuntimeError: boom" in log
    assert "fakes.py" in log


def test_a_dead_ollama_names_the_cause_and_the_fix(project, capsys):
    dead = raising(ConnectionError("Failed to connect to Ollama."))
    code = main([URL], replace(Recorder().steps(), describe_frames=dead))
    lines = capsys.readouterr().err.splitlines()
    assert code == 1
    assert "reel2spec: the step 'Describe the frames' failed." in lines
    assert "  Cause: Ollama does not answer" in lines
    assert "  Fix:   Start it with `ollama serve`, then run again" in lines


def test_a_login_wall_gives_the_same_block(project, capsys):
    rec = Recorder()
    steps = replace(rec.steps(), fetch_reel=failing_fetch_for(rec, "abc123", LoginRequired("w")))
    assert main([URL], steps, now=fixed) == 2
    assert capsys.readouterr().err.splitlines()[-4:] == [
        "reel2spec: the step 'Fetch the Reel' failed.",
        "  Cause: Instagram asks for a login",
        "  Fix:   Export a cookies file from a throwaway account, "
        "then pass it with --cookies or REEL2SPEC_COOKIES",
        f"  Log:   {LOG_PATH}",
    ]


def test_the_log_holds_the_flags_and_each_step_and_no_evidence_text(project):
    assert main([URL, "--no-comments"], Recorder().steps(), now=fixed) == 0
    log = (project / LOG_PATH).read_text()
    assert "INFO start abc123" in log
    assert "no_comments=True" in log and "openrouter=False" in log
    for number, title in enumerate(STEP_TITLES, 1):
        assert f"INFO step {number}/7 {title}: " in log
    assert "INFO done: specs/abc123.md" in log
    assert "<evidence>" not in log


def test_the_key_never_reaches_the_terminal_or_the_log(project, capsys, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-cli-secret-7")
    leak = raising(RuntimeError("leak sk-cli-secret-7"))
    code = main([URL, "--verbose"], replace(Recorder().steps(), extract_spec=leak), now=fixed)
    err = capsys.readouterr().err
    log = (project / LOG_PATH).read_text()
    assert code == 1
    assert "RuntimeError: leak [hidden]" in err.splitlines()
    assert "sk-cli-secret-7" not in err
    assert "sk-cli-secret-7" not in log
    assert "  Cause: RuntimeError: leak [hidden]" in err.splitlines()
    assert "[hidden]" in log


class Falling:
    reasons = ("OpenRouter status 401: the key is not valid",)

    def complete(self, prompt, schema=None, images=()):
        return LlmResult("x", "m1", 1, 1, 1, degraded=True)


def test_a_fallback_shows_a_warning_with_the_reason(project, capsys):
    rec = Recorder()

    def extract_spec(evidence, provider):
        provider.complete("p")
        return SPEC

    steps = replace(
        rec.steps(), extract_spec=extract_spec, build_provider=lambda s, openrouter=False: Falling()
    )
    assert main([URL, "--openrouter"], steps, now=fixed) == 0
    lines = capsys.readouterr().err.splitlines()
    warning = (
        "Warning: OpenRouter failed: OpenRouter status 401: the key is not valid. "
        "The local model answered."
    )
    assert lines.count(warning) == 1
    assert lines.index(warning) == len(lines) - 2
    data = json.loads((project / "specs" / "abc123.json").read_text())
    assert (
        "The fallback model answered: OpenRouter status 401: the key is not valid"
        in data["findings"]
    )
    assert "WARNING" in (project / LOG_PATH).read_text()


def test_no_warning_when_no_fallback_happened(project, capsys):
    main([URL], Recorder().steps())
    assert "Warning" not in capsys.readouterr().err


@pytest.mark.req("RS-19")
def test_the_log_holds_what_ffmpeg_wrote(project, capsys):
    error = subprocess.CalledProcessError(1, ["ffmpeg", "-i", "v.mp4"], stderr="moov atom missing")
    steps = replace(Recorder().steps(), extract_audio=raising(error))
    assert main([URL], steps, now=fixed) == 1
    assert "moov atom missing" in (project / LOG_PATH).read_text()
    assert "moov atom missing" not in capsys.readouterr().err
