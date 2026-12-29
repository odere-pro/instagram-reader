from pathlib import Path
from typing import Any

import yaml

from evidence.pack import build_evidence
from kernel.models import OcrLine, ReelInfo, Segment, Transcript

SOURCE = Path(__file__).resolve().parent / "held_out.yaml"
SEGMENT_S = 5.0
SCORE = 0.95


def _pack(index: int, reel: dict[str, Any]) -> dict[str, Any]:
    info = ReelInfo(
        id=f"heldout{index:02d}",
        url=f"https://example.invalid/reel/heldout{index:02d}",
        caption=reel["caption"],
        hashtags=reel["hashtags"],
        author_name="",
        author_handle="",
        upload_date="20260101",
        duration_s=30.0,
        comments=reel.get("comments", []),
    )
    segments = [
        Segment(start_s=SEGMENT_S * n, end_s=SEGMENT_S * (n + 1), text=text)
        for n, text in enumerate(reel["speech"])
    ]
    lines = [
        OcrLine(frame=number, text=text, score=SCORE)
        for number, texts in enumerate(reel["frames"], 1)
        for text in texts
    ]
    transcript = Transcript(language=reel.get("language", "en"), segments=segments)
    evidence = build_evidence(info, transcript, lines, reel.get("notes", []))
    return {"evidence": evidence.text, "tags": evidence.tags}


def held_out_cases(source: Path = SOURCE) -> list[dict[str, Any]]:
    reels = yaml.safe_load(source.read_text(encoding="utf-8"))
    return [
        {
            "id": f"h{index:02d}-{reel['tags'][0]}",
            "tags": reel["tags"],
            "split": "test",
            "input": _pack(index, reel),
            "expected": reel["expected"],
        }
        for index, reel in enumerate(reels, 1)
    ]
