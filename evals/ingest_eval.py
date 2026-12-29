import argparse
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from config.settings import Settings, load_settings
from evals.clips import ClipCase, is_voice, make_clip, pick_voice
from media.ffmpeg import extract_audio, extract_frames
from ocr.read import read_frames
from transcribe.whisper import transcribe

ROOT = Path(__file__).parent
DEFAULT_CASES = ROOT / "ingest" / "cases.yaml"
DEFAULT_THRESHOLDS = ROOT / "ingest" / "thresholds.yaml"
DEFAULT_WORK = Path("work") / "ingest_eval"
PASSED = 0
MISSED_BAR = 1
NO_VOICE = 3
VOICE_FIX = (
    "fix: install a voice of each language above in System Settings > Accessibility > "
    "Read & Speak > System voice > Manage Voices. "
    "An older macOS names Read & Speak as Spoken Content."
)
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")


@dataclass(frozen=True)
class CaseResult:
    id: str
    status: str
    asr_recall: float | None
    ocr_recall: float | None
    invented: int | None
    misses: list[str]
    note: str = ""


def words(text: str) -> list[str]:
    return WORD.findall(text.lower().replace("\u2019", "'"))


def word_recall(expected: str, got: str) -> tuple[float, list[str]]:
    wanted = words(expected)
    if not wanted:
        return 1.0, []
    heard = set(words(got))
    misses = [word for word in wanted if word not in heard]
    return (len(wanted) - len(misses)) / len(wanted), misses


def text_recall(expected: str, got: str) -> tuple[float, list[str]]:
    wanted = words(expected)
    if not wanted:
        return 1.0, []
    squashed = "".join(words(got))
    misses = [word for word in wanted if word.replace("'", "") not in squashed]
    return (len(wanted) - len(misses)) / len(wanted), misses


def invented_words(got: str) -> int:
    return len(words(got))


def run_case(
    case: ClipCase,
    out_dir: Path,
    settings: Settings,
    model_factory: Callable[[str, str], Any] | None = None,
    engine: Callable | None = None,
    run=subprocess.run,
) -> CaseResult:
    note = ""
    if case.voice is not None:
        voice = pick_voice(case, run)
        if voice is None:
            note = f"no {case.lang} voice is installed (preferred: {case.voice})"
            return CaseResult(case.id, "NO VOICE", None, None, None, [], note)
        if not is_voice(voice, case.voice):
            note = f"{voice} stands in for {case.voice}"
        case = replace(case, voice=voice)
    clip = make_clip(case, out_dir, run)
    audio = extract_audio(clip, out_dir / f"{case.id}_audio")
    frames_dir = out_dir / f"{case.id}_frames"
    for old in frames_dir.glob("frame_*.jpg"):
        old.unlink()
    frames = extract_frames(clip, frames_dir, settings.max_frames)
    heard_segments = transcribe(audio, settings, model_factory).segments if audio else []
    transcript = " ".join(segment.text for segment in heard_segments)
    seen = " ".join(line.text for line in read_frames(frames, engine))
    ocr_recall, ocr_misses = text_recall(case.screen_text, seen)
    misses = [f"ocr: {word}" for word in ocr_misses]
    if case.voice is None:
        heard = words(transcript)
        misses = [f"invented: {word}" for word in heard] + misses
        return CaseResult(case.id, "OK", None, ocr_recall, len(heard), misses)
    asr_recall, asr_misses = word_recall(case.speech, transcript)
    misses = [f"asr: {word}" for word in asr_misses] + misses
    return CaseResult(case.id, "OK", asr_recall, ocr_recall, None, misses, note)


def _values(results: list[CaseResult], field: str) -> list[float]:
    return [
        getattr(result, field)
        for result in results
        if result.status == "OK" and getattr(result, field) is not None
    ]


def evaluate(results: list[CaseResult], thresholds: dict) -> tuple[list[str], int]:
    bars = [
        ("asr_word_recall", "asr_recall", min),
        ("ocr_text_recall", "ocr_recall", min),
        ("invented_words", "invented", max),
    ]
    lines: list[str] = []
    voice_missing = any(result.status == "NO VOICE" for result in results)
    missed = any(result.status not in ("OK", "NO VOICE") for result in results)
    for name, field, pick in bars:
        values = _values(results, field)
        bar = thresholds[name]
        limit_kind = "min" if "min" in bar else "max"
        limit = bar[limit_kind]
        if not values:
            lines.append(f"{name}: NO DATA ({limit_kind} {limit}) FAIL")
            missed = missed or not voice_missing
            continue
        value = pick(values)
        good = value >= limit if limit_kind == "min" else value <= limit
        missed = missed or not good
        lines.append(f"{name}: {value} ({limit_kind} {limit}) {'PASS' if good else 'FAIL'}")
    for result in results:
        lines.extend(_case_lines(result))
    if voice_missing:
        lines.append(VOICE_FIX)
    if missed:
        return lines, MISSED_BAR
    return lines, NO_VOICE if voice_missing else PASSED


def _case_lines(result: CaseResult) -> list[str]:
    misses = [f"miss {result.id}: {miss}" for miss in result.misses]
    if result.status != "OK":
        detail = f", {result.note}" if result.note else ""
        return [f"case {result.id}: {result.status}{detail}", *misses]
    return [f"voice {result.id}: {result.note}", *misses] if result.note else misses


def load_cases(path: Path) -> list[ClipCase]:
    return [ClipCase(**entry) for entry in yaml.safe_load(path.read_text())]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ingest_eval")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    args = parser.parse_args(argv)
    settings = load_settings()
    thresholds = yaml.safe_load(args.thresholds.read_text())
    results = [run_case(case, args.work, settings) for case in load_cases(args.cases)]
    lines, code = evaluate(results, thresholds)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
