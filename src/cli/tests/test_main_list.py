from dataclasses import replace
from pathlib import Path

import pytest
from yt_dlp.utils import DownloadError, YoutubeDLError

from cli.fakes import SECOND, SPEC, THIRD, URL, Recorder, failing_fetch_for, fixed, raising
from cli.main import main
from config import settings as config
from fetch.download import LoginRequired
from gateway.llm import FallbackProvider, OllamaProvider, build_provider

pytestmark = pytest.mark.req("RS-18")


def test_a_reel_id_reaches_the_fetch_as_the_plain_link(project):
    rec = Recorder()
    assert main(["abc123"], rec.steps()) == 0
    assert rec.urls == [URL]
    assert (project / "specs" / "abc123.md").is_file()


def test_a_link_with_a_query_reaches_the_fetch_with_no_query(project):
    rec = Recorder()
    assert main([f"{URL}?share=x1&y=2"], rec.steps()) == 0
    assert rec.urls == [URL]


def test_a_bad_reel_value_stops_before_any_work(project, capsys):
    rec = Recorder()
    code = main(["bad!"], rec.steps())
    lines = capsys.readouterr().err.splitlines()
    assert code == 3
    assert rec.calls == []
    assert rec.openrouter is None
    assert lines[0] == "reel2spec: cannot start."
    assert lines[1] == "  Cause: Not a Reel ID or URL: 'bad!'"
    assert lines[2].startswith("  Fix:   Give an ID such as ")
    assert len(lines) == 3
    assert list((project / "work").iterdir()) == []
    assert not (project / "out").exists()


def test_one_bad_value_in_a_list_stops_the_whole_run(project):
    rec = Recorder()
    assert main(["abc123", "bad!"], rec.steps()) == 3
    assert rec.calls == []


def test_a_list_runs_each_reel_in_order_and_writes_each_spec(project, capsys):
    rec = Recorder()
    code = main(["abc123", SECOND, "ghi789"], rec.steps())
    err = capsys.readouterr().err
    assert code == 0
    assert rec.urls == [URL, SECOND, THIRD]
    for reel in ("abc123", "def456", "ghi789"):
        assert (project / "specs" / f"{reel}.md").is_file()
        assert (project / "specs" / f"{reel}.json").is_file()
    assert "[1/3 abc123] [1/7] Fetch the Reel ... " in err
    assert "[3/3 ghi789] [7/7] Write the spec ... " in err
    assert err.splitlines()[-4:] == [
        "Summary: 3 of 3 Reels done.",
        "ok      abc123  specs/abc123.md",
        "ok      def456  specs/def456.md",
        "ok      ghi789  specs/ghi789.md",
    ]


def test_one_reel_prints_no_list_label_and_no_summary(project, capsys):
    main(["abc123"], Recorder().steps())
    err = capsys.readouterr().err
    assert err.startswith("[1/7] Fetch the Reel ... ")
    assert "Summary" not in err


def test_a_repeated_reel_runs_one_time(project, capsys):
    rec = Recorder()
    assert main(["abc123", URL, f"{URL}?share=x1"], rec.steps()) == 0
    assert rec.urls == [URL]
    assert "Summary" not in capsys.readouterr().err


def test_a_failure_in_a_list_does_not_stop_the_next_reel(project, capsys):
    rec = Recorder()
    gone = DownloadError("ERROR: [Instagram] def456: HTTP Error 404: Not Found")
    steps = replace(rec.steps(), fetch_reel=failing_fetch_for(rec, "def456", gone))
    code = main(["abc123", "def456", "ghi789"], steps, now=fixed)
    lines = capsys.readouterr().err.splitlines()
    assert code == 1
    assert (project / "specs" / "abc123.md").is_file()
    assert not (project / "specs" / "def456.md").exists()
    assert (project / "specs" / "ghi789.md").is_file()
    assert "  Cause: Instagram does not give this Reel" in lines
    assert lines[-4:] == [
        "Summary: 2 of 3 Reels done.",
        "ok      abc123  specs/abc123.md",
        "failed  def456  Instagram does not give this Reel. "
        "Log: out/logs/20260102T030405Z-def456.log",
        "ok      ghi789  specs/ghi789.md",
    ]


def test_a_login_wall_in_a_list_gives_exit_1(project):
    rec = Recorder()
    steps = replace(rec.steps(), fetch_reel=failing_fetch_for(rec, "def456", LoginRequired("w")))
    assert main(["abc123", "def456"], steps) == 1


def test_each_reel_of_a_list_gets_its_own_media_folder_and_loses_it(project):
    rec = Recorder()
    main(["abc123", "def456", "ghi789"], rec.steps())
    assert len(set(rec.run_dirs)) == 3
    assert not any(folder.exists() for folder in rec.run_dirs)


def test_the_provider_is_built_one_time_for_a_list(project):
    rec = Recorder()
    built: list[bool] = []

    def build_provider(settings, openrouter=False):
        built.append(openrouter)
        return object()

    main(["abc123", "def456"], replace(rec.steps(), build_provider=build_provider))
    assert built == [False]


def test_openrouter_flag_reaches_the_provider(project):
    rec = Recorder()
    assert main([URL, "--openrouter"], rec.steps()) == 0
    assert rec.openrouter is True


def test_local_and_openrouter_exclude_each_other(project, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([URL, "--local", "--openrouter"], Recorder().steps())
    assert exit_info.value.code == 3
    assert "not allowed with" in capsys.readouterr().err


def test_a_usage_error_gives_exit_3(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([])
    assert exit_info.value.code == 3
    assert "usage: reel2spec" in capsys.readouterr().err


def test_openrouter_with_no_key_stops_before_any_work(project, capsys):
    rec = Recorder()
    code = main([URL, "--openrouter"], replace(rec.steps(), build_provider=build_provider))
    lines = capsys.readouterr().err.splitlines()
    assert code == 3
    assert rec.calls == []
    assert lines[0] == "reel2spec: cannot start."
    assert lines[1] == "  Cause: No OpenRouter key"
    assert "OPENROUTER_API_KEY" in lines[2] and ".env" in lines[2]


def provider_of_a_run(project, argv: list[str]) -> object:
    rec = Recorder()
    seen: list[object] = []

    def extract_spec(evidence, provider):
        seen.append(provider.provider)
        return SPEC

    steps = replace(rec.steps(), build_provider=build_provider, extract_spec=extract_spec)
    assert main(argv, steps) == 0
    return seen[0]


def test_the_default_is_the_local_model_also_with_a_key(project, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k-cli-1")
    assert isinstance(provider_of_a_run(project, [URL]), OllamaProvider)
    assert isinstance(provider_of_a_run(project, [URL, "--local"]), OllamaProvider)


def test_openrouter_with_a_key_from_the_shell(project, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k-cli-1")
    assert isinstance(provider_of_a_run(project, [URL, "--openrouter"]), FallbackProvider)


def test_openrouter_with_a_key_from_dot_env(project, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", Path(".env"))
    (project / ".env").write_text("OPENROUTER_API_KEY=k-cli-2\n")
    assert isinstance(provider_of_a_run(project, [URL, "--openrouter"]), FallbackProvider)


def test_a_missing_cookies_file_stops_before_any_work(project, capsys):
    rec = Recorder()
    code = main([URL, "--cookies", "gone.txt"], rec.steps())
    lines = capsys.readouterr().err.splitlines()
    assert code == 3
    assert rec.calls == []
    assert lines[1] == "  Cause: No cookies file at gone.txt"
    assert "--cookies" in lines[2]


def test_bad_settings_stop_with_exit_3(project, capsys):
    (project / "reel2spec.toml").write_text("bogus = 1\n")
    rec = Recorder()
    code = main([URL], rec.steps())
    lines = capsys.readouterr().err.splitlines()
    assert code == 3
    assert rec.calls == []
    assert lines[1].startswith("  Cause: Bad settings: ")
    assert "bogus" in lines[1]
    assert "reel2spec.toml" in lines[2]


@pytest.mark.parametrize(
    "error",
    [
        AttributeError("'NoneType' object has no attribute 'strip'"),
        ZeroDivisionError("division by zero"),
        AssertionError("no frame"),
        ImportError("no engine"),
        YoutubeDLError("no format"),
    ],
)
def test_an_error_of_another_kind_in_a_list_does_not_stop_the_next_reel(project, capsys, error):
    rec = Recorder()
    steps = replace(rec.steps(), fetch_reel=failing_fetch_for(rec, "def456", error))
    code = main(["abc123", "def456", "ghi789"], steps, now=fixed)
    lines = capsys.readouterr().err.splitlines()
    assert code == 1
    assert (project / "specs" / "ghi789.md").is_file()
    assert lines[-4] == "Summary: 2 of 3 Reels done."
    assert lines[-2].startswith(f"failed  def456  {type(error).__name__}")


@pytest.mark.req("RS-19")
@pytest.mark.parametrize("name", ["work", "specs", "out"])
def test_a_folder_that_cannot_be_made_stops_before_any_work(project, capsys, name):
    if (project / name).is_dir():
        (project / name).rmdir()
    (project / name).write_text("a file")
    rec = Recorder()
    assert main(["abc123", SECOND], rec.steps()) == 3
    lines = capsys.readouterr().err.splitlines()
    assert lines[0] == "reel2spec: cannot start."
    assert lines[1].startswith(f"  Cause: Cannot write to the folder {name}")
    assert len(lines) == 3
    assert rec.calls == []


@pytest.mark.req("RS-19")
def test_an_env_file_that_is_no_text_stops_with_its_name(project, capsys, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", Path(".env"))
    (project / ".env").write_bytes(b"OPENROUTER_API_KEY=\xff\xfe")
    rec = Recorder()
    assert main(["abc123"], rec.steps()) == 3
    err = capsys.readouterr().err
    assert "Bad settings: cannot read .env: UnicodeDecodeError" in err
    assert "read access" in err
    assert rec.calls == []


@pytest.mark.req("RS-18")
def test_a_reader_that_fails_by_its_own_error_does_not_stop_the_next_reel(project, capsys):
    from rapidocr_onnxruntime.utils.infer_engine import ONNXRuntimeError

    from ocr.read import engine_errors, guarded

    rec = Recorder()
    broken = guarded(raising(ONNXRuntimeError("bad shape")), engine_errors)
    steps = replace(rec.steps(), read_frames=lambda frames, is_card=None: broken("f1.jpg"))
    assert main(["abc123", SECOND], steps) == 1
    err = capsys.readouterr().err
    assert rec.urls == [URL, SECOND]
    assert "The text reader failed: ONNXRuntimeError" in err
    assert "Traceback" not in err
