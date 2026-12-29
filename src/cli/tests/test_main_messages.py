from dataclasses import replace

import pytest

from cli.fakes import LOG_PATH, SECOND, SPEC, URL, Recorder, boom, fixed
from cli.main import main
from gateway.fakes import FakeProvider
from gateway.llm import FallbackProvider
from gateway.openrouter import ProviderError, status_error
from kernel.models import Segment

pytestmark = pytest.mark.req("RS-19")

BAD_KEY = "OpenRouter status 401: the key is not valid"
SLOW = "OpenRouter did not answer in time"


def with_models(rec: Recorder, primary: FakeProvider, local: FakeProvider):
    def extract_spec(evidence, provider):
        provider.complete("p")
        return SPEC

    base = FallbackProvider(primary, local)
    return replace(
        rec.steps(), extract_spec=extract_spec, build_provider=lambda s, openrouter=False: base
    )


def warnings(err: str) -> list[str]:
    return [line for line in err.splitlines() if line.startswith("Warning: ")]


def test_verbose_never_shows_the_answer_of_the_model(project, capsys) -> None:
    answer = {"start_s": "private words of the reel"}

    def bad_answer(evidence, provider):
        Segment.model_validate(answer)

    steps = replace(Recorder().steps(), extract_spec=bad_answer)
    assert main([URL, "--verbose"], steps, now=fixed) == 1
    err = capsys.readouterr().err
    assert "in bad_answer" in err
    assert "ValidationError: " in err
    assert "private words" not in err


def test_a_bad_key_with_a_dead_local_model_names_the_key_on_screen_and_in_the_log(
    project, capsys
) -> None:
    steps = with_models(
        Recorder(), FakeProvider([status_error(401)]), FakeProvider([ConnectionError("down")])
    )
    assert main([URL, "--openrouter"], steps, now=fixed) == 1
    err = capsys.readouterr().err
    assert warnings(err) == [
        f"Warning: OpenRouter failed: {BAD_KEY}. The local model gave no answer."
    ]
    assert "  Cause: Ollama does not answer" in err.splitlines()
    assert BAD_KEY in (project / LOG_PATH).read_text()


def test_the_second_reel_shows_its_own_reason_only(project, capsys) -> None:
    primary = FakeProvider([ProviderError(SLOW), status_error(429)])
    steps = with_models(Recorder(), primary, FakeProvider(["one", "two"]))
    assert main([URL, SECOND, "--openrouter"], steps) == 0
    first, second = warnings(capsys.readouterr().err)
    assert SLOW in first
    assert SLOW not in second
    assert "status 429" in second


def test_a_good_second_reel_shows_no_warning(project, capsys) -> None:
    primary = FakeProvider([ProviderError(SLOW), "good"])
    steps = with_models(Recorder(), primary, FakeProvider(["one"]))
    assert main([URL, SECOND, "--openrouter"], steps) == 0
    assert len(warnings(capsys.readouterr().err)) == 1


@pytest.mark.req("RS-12")
@pytest.mark.parametrize("fails", [False, True])
def test_keep_media_shows_the_folder_on_screen_and_in_the_log(project, capsys, fails) -> None:
    rec = Recorder()
    steps = replace(rec.steps(), extract_spec=boom) if fails else rec.steps()
    assert main([URL, "--keep-media"], steps, now=fixed) == int(fails)
    folder = rec.run_dirs[0]
    assert f"Media: {folder}" in capsys.readouterr().err.splitlines()
    assert f"media: {folder}" in (project / LOG_PATH).read_text()


@pytest.mark.req("RS-12")
def test_no_media_line_when_the_media_is_deleted(project, capsys) -> None:
    main([URL], Recorder().steps())
    assert "Media" not in capsys.readouterr().err


@pytest.mark.req("RS-18")
@pytest.mark.parametrize("argv", [["-Ab3_x-9Zq1"], ["--no-comments", "-Ab3_x-9Zq1"]])
def test_an_id_that_starts_with_a_dash_is_a_reel(project, argv: list[str]) -> None:
    rec = Recorder()
    assert main(argv, rec.steps()) == 0
    assert rec.urls == ["https://www.instagram.com/reel/-Ab3_x-9Zq1/"]


@pytest.mark.req("RS-18")
@pytest.mark.parametrize(
    "argv",
    [
        [URL, "-local"],
        [URL, "-keep-media"],
        [URL, "--keepmedia"],
        [URL, "--cookies", "-Ab3_x-9Zq1"],
    ],
)
def test_a_wrong_flag_is_still_a_usage_error(project, argv: list[str]) -> None:
    rec = Recorder()
    with pytest.raises(SystemExit) as exit_info:
        main(argv, rec.steps())
    assert exit_info.value.code == 3
    assert rec.calls == []


@pytest.mark.req("RS-02")
def test_a_home_path_after_the_cookies_flag_is_opened(project, monkeypatch):
    monkeypatch.setenv("HOME", str(project))
    (project / "c.txt").write_text("x")
    rec = Recorder()
    assert main([URL, "--cookies=~/c.txt"], rec.steps()) == 0
    assert rec.settings.cookies_path == project / "c.txt"
