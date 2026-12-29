import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from media.ports import Runner
from media.runner import SubprocessRunner

FRAME_FILTER = (
    "select='gt(scene,0.3)+gte(t-prev_selected_t,1)+isnan(prev_selected_t)',"
    "scale='min(1080,iw)':-2"
)


NO_STREAM = "does not contain any stream"


def _run_ffmpeg(
    args: list[str],
    runner: Runner,
    accepted: Callable[[subprocess.CompletedProcess[str]], bool] = lambda result: False,
) -> subprocess.CompletedProcess[str]:
    command = ["ffmpeg", "-y", "-loglevel", "error", *args]
    result = runner.run(command)
    if result.returncode != 0 and not accepted(result):
        if result.stderr:
            sys.stderr.write(result.stderr)
        raise subprocess.CalledProcessError(
            result.returncode, command, result.stdout, result.stderr
        )
    return result


def _has_no_sound(result: subprocess.CompletedProcess[str]) -> bool:
    return result.returncode != 0 and NO_STREAM in (result.stderr or "")


def extract_audio(video: Path, out_dir: Path, runner: Runner | None = None) -> Path | None:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "audio.wav"
    result = _run_ffmpeg(
        ["-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(target)],
        runner or SubprocessRunner(),
        accepted=_has_no_sound,
    )
    return None if _has_no_sound(result) else target


def probe_duration(video: Path, runner: Runner | None = None) -> float:
    result = (runner or SubprocessRunner()).run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1",
            str(video),
        ]
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def _even_indices(total: int, count: int) -> list[int]:
    if count == 1:
        return [0]
    return sorted({round(i * (total - 1) / (count - 1)) for i in range(count)})


def _frame_number(frame: Path) -> int:
    return int(frame.stem.removeprefix("frame_"))


def extract_frames(
    video: Path, out_dir: Path, max_frames: int, runner: Runner | None = None
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    _run_ffmpeg(
        [
            "-i", str(video),
            "-vf", FRAME_FILTER,
            "-fps_mode", "vfr",
            "-q:v", "3",
            str(out_dir / "frame_%03d.jpg"),
        ],
        runner or SubprocessRunner(),
    )
    frames = sorted(out_dir.glob("frame_*.jpg"), key=_frame_number)
    if len(frames) <= max_frames:
        return frames
    keep = set(_even_indices(len(frames), max_frames))
    kept: list[Path] = []
    for index, frame in enumerate(frames):
        if index in keep:
            kept.append(frame)
        else:
            frame.unlink()
    return kept
