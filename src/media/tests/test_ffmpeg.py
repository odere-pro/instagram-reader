import subprocess
import wave
from pathlib import Path

import pytest
from PIL import Image

from media.ffmpeg import extract_audio, extract_frames, probe_duration

pytestmark = [pytest.mark.req("RS-04"), pytest.mark.real_tool]


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("clip") / "clip.mp4"
    subprocess.run(  # noqa: S603
        [  # noqa: S607
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=3:size=640x360:rate=25",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


def test_extract_audio_writes_16k_mono_wav(clip: Path, tmp_path: Path) -> None:
    result = extract_audio(clip, tmp_path)
    assert result == tmp_path / "audio.wav"
    with wave.open(str(result)) as handle:
        assert handle.getnchannels() == 1
        assert handle.getframerate() == 16000
        assert handle.getsampwidth() == 2


def test_extract_frames_keep_source_width_up_to_1080(clip: Path, tmp_path: Path) -> None:
    frames = extract_frames(clip, tmp_path, 16)
    assert frames == sorted(frames)
    for frame in frames:
        with Image.open(frame) as image:
            assert image.width == 640


def test_extract_frames_gives_one_frame_each_second(clip: Path, tmp_path: Path) -> None:
    assert len(extract_frames(clip, tmp_path, 16)) >= 3


def test_probe_duration_reads_the_clip_length(clip: Path) -> None:
    assert 2.5 <= probe_duration(clip) <= 3.5


def test_probe_duration_of_a_missing_file_is_zero(tmp_path: Path) -> None:
    assert probe_duration(tmp_path / "missing.mp4") == 0.0


def test_extract_frames_limit_deletes_dropped(clip: Path, tmp_path: Path) -> None:
    frames = extract_frames(clip, tmp_path, 1)
    assert len(frames) == 1
    assert sorted(tmp_path.glob("frame_*.jpg")) == frames


def test_extract_frames_even_steps_keeps_count(clip: Path, tmp_path: Path) -> None:
    all_frames = extract_frames(clip, tmp_path / "all", 100)
    assert len(all_frames) >= 2
    kept = extract_frames(clip, tmp_path / "kept", 2)
    assert len(kept) == 2


def test_failed_ffmpeg_raises(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        extract_audio(tmp_path / "missing.mp4", tmp_path)


def test_a_clip_with_no_sound_track_gives_no_audio(tmp_path: Path) -> None:
    silent = tmp_path / "silent.mp4"
    subprocess.run(  # noqa: S603
        [  # noqa: S607
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=duration=1:size=64x64:rate=5",
            str(silent),
        ],
        check=True,
    )
    assert extract_audio(silent, tmp_path) is None
