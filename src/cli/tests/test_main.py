import json
import re
from dataclasses import replace

import pytest

from cli.fakes import (
    SPEC,
    URL,
    Recorder,
    boom,
)
from cli.main import main
from fetch.download import LoginRequired
from kernel.models import (
    Spec,
)

pytestmark = pytest.mark.req("RS-12")


def test_runs_steps_in_order_and_writes_files(project):
    rec = Recorder()
    assert main([URL], rec.steps()) == 0
    assert rec.calls == [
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
    data = json.loads((project / "specs" / "abc123.json").read_text())
    assert data["spec"] == SPEC.model_dump()
    assert data["findings"] == ["dropped one", "finding one"]
    assert "finding one" in (project / "specs" / "abc123.md").read_text()


def test_evidence_pack_saved_next_to_spec(project):
    rec = Recorder()
    assert main([URL], rec.steps()) == 0
    saved = (project / "specs" / "abc123.evidence.txt").read_text()
    assert saved == "<evidence>\n</evidence>"


def test_stats_hold_prompt_version_and_counts(project):
    from spec.prompt import PROMPT_VERSION

    rec = Recorder()
    main([URL], rec.steps())
    assert rec.stats["prompt_version"] == PROMPT_VERSION
    assert rec.stats["segments"] == 1
    assert rec.stats["frames"] == 2
    assert rec.stats["ocr_lines"] == 1


def test_media_deleted_by_default(project):
    rec = Recorder()
    main([URL], rec.steps())
    assert not rec.run_dirs[0].exists()
    assert list((project / "work").iterdir()) == []


def test_keep_media_keeps_folder(project):
    rec = Recorder()
    main([URL, "--keep-media"], rec.steps())
    assert rec.run_dirs[0].exists()
    assert rec.run_dirs[0].parent == project / "work"


def test_media_deleted_after_error(project):
    rec = Recorder()
    steps = replace(rec.steps(), extract_spec=boom)
    assert main([URL], steps) == 1
    assert not rec.run_dirs[0].exists()
    assert (project / "work").exists()


def test_login_required_returns_2(project, capsys):
    rec = Recorder()

    def fetch_reel(url, settings, work_dir, downloader=None):
        rec.run_dirs.append(work_dir)
        raise LoginRequired("wall")

    code = main([URL], replace(rec.steps(), fetch_reel=fetch_reel))
    err = capsys.readouterr().err
    assert code == 2
    assert "--cookies" in err
    assert "REEL2SPEC_COOKIES" in err
    assert not rec.run_dirs[0].exists()


def test_flags_reach_steps(project):
    rec = Recorder()
    cookies = project / "cookies.txt"
    cookies.write_text("secret")
    main([URL, "--cookies", str(cookies), "--local", "--no-comments"], rec.steps())
    assert rec.settings.cookies_path == cookies
    assert rec.openrouter is False
    assert rec.include_comments is False


def test_defaults_for_flags(project):
    rec = Recorder()
    main([URL], rec.steps())
    assert rec.settings.cookies_path is None
    assert rec.openrouter is False
    assert rec.include_comments is True


def test_help_shows_url_and_flags(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    out = capsys.readouterr().out
    flags = ("--cookies", "--local", "--openrouter", "--no-comments", "--keep-media", "--verbose")
    for word in ("ID or URL of a Reel", "one or more", *flags):
        assert word in out


def test_frame_notes_keep_the_numbers_of_the_picked_frames(project):
    rec = Recorder()
    main([URL], rec.steps())
    assert rec.frame_numbers == [1, 2]


def test_stats_count_the_dropped_promotion_lines(project):
    rec = Recorder()
    main([URL], rec.steps())
    assert rec.stats["promotion_lines_dropped"] == 2


def test_duration_comes_from_the_video_when_the_fetch_gives_none(project):
    rec = Recorder()
    rec.duration_s = 0.0
    main([URL], rec.steps())
    assert rec.info.duration_s == 14.4


def test_duration_of_the_fetch_wins(project):
    rec = Recorder()
    main([URL], rec.steps())
    assert rec.info.duration_s == 3.0


def test_progress_shows_each_step_with_its_result(project, capsys):
    main([URL], Recorder().steps())
    captured = capsys.readouterr()
    assert captured.out == ""
    lines = [re.sub(r"\(\d+\.\d s\)", "(T)", line) for line in captured.err.splitlines()]
    assert lines[:7] == [
        "[1/7] Fetch the Reel ... abc123, 3 s of video (T)",
        "[2/7] Extract the audio and the frames ... 2 frames (T)",
        "[3/7] Transcribe the speech ... 1 segments, language en (T)",
        "[4/7] Read the on-screen text ... 1 lines, 0 subtitle lines dropped (T)",
        "[5/7] Describe the frames ... 2 notes (T)",
        "[6/7] Redraw the infographics ... 0 infographics (T)",
        "[7/7] Write the spec ... 0 insights, 0 flow stages, "
        "0 facts, 0 entities, 0 claims, 2 findings (T)",
    ]
    assert re.fullmatch(r"Done in \d+ s\. Spec: specs/abc123\.md", lines[7])
    assert len(lines) == 8


def test_verbose_shows_the_full_error(project, capsys):
    code = main([URL, "--verbose"], replace(Recorder().steps(), extract_spec=boom))
    err = capsys.readouterr().err
    assert code == 1
    assert "in boom" in err
    assert "RuntimeError: boom" in err.splitlines()


def test_a_bad_model_answer_gives_a_plain_message(project, capsys):
    def bad_answer(evidence, provider):
        Spec.model_validate_json("{")

    code = main([URL], replace(Recorder().steps(), extract_spec=bad_answer))
    err = capsys.readouterr().err
    assert code == 1
    assert "  Cause: The model gave no valid spec in 5 tries" in err.splitlines()
