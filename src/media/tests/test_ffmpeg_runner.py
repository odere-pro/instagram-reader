import subprocess
from pathlib import Path

import pytest

from media.fakes import FakeRunner
from media.ffmpeg import extract_audio, extract_frames, probe_duration

pytestmark = pytest.mark.req("RS-04")


def done(code: int, out: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout=out, stderr="")


def failed(code: int, err: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout="", stderr=err)


def make_frames(out_dir: Path, count: int) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"frame_{i:03d}.jpg" for i in range(1, count + 1)]
    for path in paths:
        path.write_bytes(b"x")
    return paths


def test_extract_audio_runs_ffmpeg_once_with_the_wav_target(tmp_path: Path) -> None:
    runner = FakeRunner([done(0)])
    target = extract_audio(Path("v.mp4"), tmp_path, runner)
    assert target == tmp_path / "audio.wav"
    assert len(runner.calls) == 1
    assert runner.calls[0][:4] == ["ffmpeg", "-y", "-loglevel", "error"]
    assert runner.calls[0][-1] == str(target)


def test_a_failed_ffmpeg_raises_called_process_error(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError) as caught:
        extract_audio(Path("v.mp4"), tmp_path, FakeRunner([done(1)]))
    assert caught.value.cmd[0] == "ffmpeg"


def test_probe_duration_reads_the_runner_output() -> None:
    runner = FakeRunner([done(0, "2.5\n")])
    assert probe_duration(Path("v.mp4"), runner) == 2.5
    assert runner.calls[0][0] == "ffprobe"


def test_probe_duration_of_a_bad_answer_is_zero() -> None:
    assert probe_duration(Path("v.mp4"), FakeRunner([done(1, "")])) == 0.0


@pytest.mark.req("RS-32")
def test_a_failed_ffmpeg_writes_its_error_text_to_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(subprocess.CalledProcessError) as caught:
        extract_audio(Path("v.mp4"), tmp_path, FakeRunner([failed(2, "bad input")]))
    assert caught.value.returncode == 2
    assert caught.value.stderr == "bad input"
    assert capsys.readouterr().err == "bad input"


@pytest.mark.req("RS-32")
def test_a_failed_ffmpeg_without_error_text_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        extract_audio(Path("v.mp4"), tmp_path, FakeRunner([failed(1, "")]))
    assert capsys.readouterr().err == ""


@pytest.mark.req("RS-32")
def test_extract_frames_runs_ffmpeg_once_with_the_frame_pattern(tmp_path: Path) -> None:
    runner = FakeRunner([done(0)])
    assert extract_frames(Path("v.mp4"), tmp_path / "f", 5, runner) == []
    assert len(runner.calls) == 1
    assert runner.calls[0][:4] == ["ffmpeg", "-y", "-loglevel", "error"]
    assert runner.calls[0][-1] == str(tmp_path / "f" / "frame_%03d.jpg")


@pytest.mark.req("RS-32")
def test_extract_frames_keeps_all_frames_up_to_the_maximum(tmp_path: Path) -> None:
    expected = make_frames(tmp_path, 3)
    assert extract_frames(Path("v.mp4"), tmp_path, 3, FakeRunner([done(0)])) == expected


@pytest.mark.req("RS-32")
def test_extract_frames_thins_to_even_frames_and_deletes_the_rest(tmp_path: Path) -> None:
    frames = make_frames(tmp_path, 5)
    kept = extract_frames(Path("v.mp4"), tmp_path, 3, FakeRunner([done(0)]))
    assert kept == [frames[0], frames[2], frames[4]]
    assert sorted(tmp_path.glob("frame_*.jpg")) == kept


@pytest.mark.req("RS-32")
def test_extract_frames_with_a_maximum_of_one_keeps_the_first_frame(tmp_path: Path) -> None:
    frames = make_frames(tmp_path, 4)
    kept = extract_frames(Path("v.mp4"), tmp_path, 1, FakeRunner([done(0)]))
    assert kept == [frames[0]]
    assert sorted(tmp_path.glob("frame_*.jpg")) == [frames[0]]


@pytest.mark.req("RS-32")
def test_a_failed_frame_extraction_raises(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError) as caught:
        extract_frames(Path("v.mp4"), tmp_path, 3, FakeRunner([failed(1, "")]))
    assert caught.value.cmd[0] == "ffmpeg"


def test_a_clip_with_no_sound_track_gives_no_audio(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = FakeRunner([failed(234, "Output file does not contain any stream")])
    assert extract_audio(Path("v.mp4"), tmp_path, runner) is None
    assert capsys.readouterr().err == ""


@pytest.mark.req("RS-32")
def test_extract_frames_keeps_the_time_order_over_999_frames(tmp_path: Path) -> None:
    frames = make_frames(tmp_path, 1201)
    assert extract_frames(Path("v.mp4"), tmp_path, 1201, FakeRunner([done(0)])) == frames


@pytest.mark.req("RS-32")
def test_extract_frames_thins_over_999_frames_in_even_steps(tmp_path: Path) -> None:
    frames = make_frames(tmp_path, 1201)
    kept = extract_frames(Path("v.mp4"), tmp_path, 4, FakeRunner([done(0)]))
    assert kept == [frames[0], frames[400], frames[800], frames[1200]]
