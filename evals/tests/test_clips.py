import subprocess
from pathlib import Path

import pytest

from evals.clips import ClipCase, make_clip, pick_voice

pytestmark = pytest.mark.req("RS-13")

ALVA = "Alva (Swedish (Sweden)) sv_SE    # Hej! Jag heter Alva.\n"
KLARA = "Klara (Enhanced)    sv_SE    # Hej! Jag heter Klara.\n"
OSKAR = "Oskar               sv_SE    # Hej! Jag heter Oskar.\n"
SAMANTHA = "Samantha            en_US    # Hello! My name is Samantha.\n"
BELLS = "Bells               en_US    # Hello! My name is Bells.\n"
EDDY_DE = "Eddy (German (Germany)) de_DE    # Hallo! Ich heiße Eddy.\n"
EDDY_EN = "Eddy (English (US)) en_US    # Hello! My name is Eddy.\n"


class Recorder:
    def __init__(self, stdout: str = "") -> None:
        self.calls: list[list[str]] = []
        self.stdout = stdout

    def __call__(self, command, **kwargs):
        self.calls.append([str(part) for part in command])
        return subprocess.CompletedProcess(command, 0, stdout=self.stdout, stderr="")


def swedish(voice: str = "Alva") -> ClipCase:
    return ClipCase("sv", "sv", voice, "hej", "Hej")


def test_the_preferred_voice_comes_first_with_its_full_name():
    run = Recorder(KLARA + SAMANTHA + ALVA)
    assert pick_voice(swedish(), run) == "Alva (Swedish (Sweden))"
    assert run.calls == [["say", "-v", "?"]]


@pytest.mark.parametrize("listing", [OSKAR + SAMANTHA + KLARA, KLARA + OSKAR + SAMANTHA])
def test_a_voice_of_the_same_language_stands_in_in_a_fixed_order(listing):
    assert pick_voice(swedish(), Recorder(listing)) == "Klara (Enhanced)"


@pytest.mark.parametrize("listing", ["", "\n", SAMANTHA, SAMANTHA + EDDY_DE])
def test_no_voice_of_the_language_gives_no_voice(listing):
    assert pick_voice(swedish(), Recorder(listing)) is None


def test_the_preferred_name_in_another_language_does_not_stand_in():
    assert pick_voice(swedish("Eddy"), Recorder(EDDY_DE)) is None
    english = ClipCase("en", "en", "Eddy", "hi", "Hi")
    assert pick_voice(english, Recorder(EDDY_DE + EDDY_EN)) == "Eddy (English (US))"


def test_the_preferred_name_must_match_in_full():
    assert pick_voice(swedish("Osk"), Recorder(OSKAR + KLARA)) == "Klara (Enhanced)"


def test_a_novelty_voice_stands_in_last():
    english = ClipCase("en", "en", "Kate", "hi", "Hi")
    assert pick_voice(english, Recorder(BELLS + SAMANTHA)) == "Samantha"
    assert pick_voice(english, Recorder(BELLS)) == "Bells"


def test_make_clip_joins_speech_and_text(tmp_path: Path):
    case = ClipCase("en", "en", "Samantha", "hello there", "Hello screen")
    run = Recorder()
    clip = make_clip(case, tmp_path, run)
    assert clip == tmp_path / "en.mp4"
    programs = [call[0] for call in run.calls]
    assert programs == ["say", "ffmpeg", "ffmpeg"] or programs == ["say", "ffmpeg"]
    say = run.calls[0]
    assert say[1:3] == ["-v", "Samantha"]
    assert "hello there" in say
    assert run.calls[-1][-1] == str(clip)
    assert (tmp_path / "en.png").exists()


def test_make_clip_without_voice_uses_440_hz_tone(tmp_path: Path):
    case = ClipCase("tone", "en", None, "", "Only text")
    run = Recorder()
    make_clip(case, tmp_path, run)
    assert all(call[0] != "say" for call in run.calls)
    assert any("sine=frequency=440" in " ".join(call) for call in run.calls)


def test_make_clip_propagates_failure(tmp_path: Path):
    def failing(command, **kwargs):
        raise subprocess.CalledProcessError(1, command)

    case = ClipCase("en", "en", "Samantha", "hi", "Hi")
    with pytest.raises(subprocess.CalledProcessError):
        make_clip(case, tmp_path, failing)


def test_clip_case_is_frozen():
    case = ClipCase("a", "en", None, "", "")
    with pytest.raises(AttributeError):
        case.id = "b"
