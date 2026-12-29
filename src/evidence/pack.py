import re
from collections.abc import Callable, Iterable

from evidence.promotion import (
    call_word,
    is_promotion,
    letters,
    names_topic,
    promotion_spans,
    without_promotion,
    without_spans,
)
from kernel.ending import in_end_part
from kernel.models import Evidence, OcrLine, ReelInfo, Transcript
from kernel.untrusted import comment_key, one_line

CARD_CALL = re.compile(r"\b[Cc]omment\s+(?:the\s+word\s+)?[\"'\u201c\u2018]?[A-Z]{3,}")


def useful_comments(comments: list[str], word: str) -> list[str]:
    seen: set[str] = set()
    kept: list[str] = []
    for comment in comments:
        key = comment_key(comment)
        if not key or key in seen or letters(comment) == word:
            continue
        seen.add(key)
        kept.append(comment)
    return kept


def _speech(transcript: Transcript) -> str:
    return " ".join(segment.text for segment in transcript.segments)


def _asked_word(caption: str, transcript: Transcript) -> str:
    return call_word(caption) or call_word(_speech(transcript))


def _bare_word(
    word: str, caption: str, transcript: Transcript, screen: Iterable[OcrLine]
) -> str:
    texts = [caption, _speech(transcript), *(line.text for line in screen)]
    return "" if names_topic(word, texts) else word


def card_test(
    caption: str, transcript: Transcript, screen: Iterable[OcrLine] = ()
) -> Callable[[str], bool]:
    word = _bare_word(_asked_word(caption, transcript), caption, transcript, screen)

    def is_card(text: str) -> bool:
        return bool(CARD_CALL.search(text)) or is_promotion(text, word)

    return is_card


def without_end_cards(
    lines: list[OcrLine], frame_count: int, caption: str, transcript: Transcript
) -> tuple[list[OcrLine], set[int], int]:
    is_card = card_test(caption, transcript, lines)
    calls = [line for line in lines if is_card(line.text)]
    footers = {
        letters(line.text) for line in calls if not in_end_part(line.frame, frame_count)
    }
    cards = {
        line.frame
        for line in calls
        if in_end_part(line.frame, frame_count) and letters(line.text) not in footers
    }
    kept = [line for line in lines if line.frame not in cards]
    return kept, cards, len(lines) - len(kept)


def pack_lines(
    lines: list[OcrLine], caption: str, transcript: Transcript
) -> list[OcrLine]:
    word = _bare_word(_asked_word(caption, transcript), caption, transcript, lines)
    return _without_calls(lines, word)


def _without_calls(lines: list[OcrLine], word: str) -> list[OcrLine]:
    return [line for line in lines if one_line(line.text) and not is_promotion(line.text, word)]


def _timestamp(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"


def build_evidence(
    info: ReelInfo,
    transcript: Transcript,
    ocr_lines: list[OcrLine],
    frame_notes: list[str],
    include_comments: bool = True,
    frame_numbers: list[int] | None = None,
) -> Evidence:
    asked = _asked_word(info.caption, transcript)
    word = _bare_word(asked, info.caption, transcript, ocr_lines)
    caption, dropped = without_promotion(info.caption, word)
    speech_pairs, speech_dropped = _speech_pairs(transcript, word)
    dropped += speech_dropped
    pairs: list[tuple[str, str]] = [
        ("[CAPTION]", caption),
        ("[HASHTAGS]", " ".join(info.hashtags)),
        ("[AUTHOR]", _author(info)),
        ("[LANG]", transcript.language),
    ]
    pairs += speech_pairs
    dropped += sum(is_promotion(line.text, word) for line in ocr_lines)
    pairs += [(f"[OCR f{line.frame}]", line.text) for line in _without_calls(ocr_lines, word)]
    numbers = frame_numbers or list(range(1, len(frame_notes) + 1))
    for number, note in zip(numbers, frame_notes, strict=False):
        kept, calls = without_promotion(note, word)
        dropped += calls
        pairs.append((f"[FRAME f{number}]", kept))
    if include_comments:
        comments = useful_comments(info.comments, asked)
        pairs += [(f"[COMMENT {n}]", c) for n, c in enumerate(comments, 1)]

    lines: list[str] = []
    tags: list[str] = []
    for tag, raw in pairs:
        text = one_line(raw)
        if not text:
            continue
        lines.append(f"{tag} {text}")
        if tag not in tags:
            tags.append(tag)
    return Evidence(
        text="\n".join(["<evidence>", *lines, "</evidence>"]),
        tags=tags,
        promotion_dropped=dropped,
    )


def _speech_pairs(transcript: Transcript, word: str) -> tuple[list[tuple[str, str]], int]:
    offsets: list[int] = []
    offset = 0
    for segment in transcript.segments:
        offsets.append(offset)
        offset += len(segment.text) + 1
    spans, count = promotion_spans(_speech(transcript), word, joints=offsets)
    pairs = [
        (f"[ASR {_timestamp(segment.start_s)}]", without_spans(segment.text, spans, start))
        for segment, start in zip(transcript.segments, offsets, strict=True)
    ]
    return pairs, count


def _author(info: ReelInfo) -> str:
    name = one_line(info.author_name)
    handle = one_line(info.author_handle).lstrip("@")
    if name and handle:
        return f"{name} (@{handle})"
    if handle:
        return f"@{handle}"
    return name
