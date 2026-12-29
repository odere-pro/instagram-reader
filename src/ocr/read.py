import re
from collections import Counter
from collections.abc import Callable
from difflib import SequenceMatcher
from functools import cache, lru_cache
from importlib import import_module
from pathlib import Path

from kernel.ending import in_end_part
from kernel.models import OcrLine, Transcript
from kernel.quiet import native_noise_hidden

MIN_SCORE = 0.6
HEADER_SHARE = 0.8
HEADER_MIN_FRAMES = 3
ROW_SHARE = 0.5
CELL_GAP = " | "
COVER_SHARE = 0.8
MIN_CHARACTERS = 2
SCENE_SHARE = 0.6
SCROLL_SHARE = 0.5
SAME_TEXT = 0.85
READ_FRAMES = 512
WORDS = re.compile(r"\w+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
ONE_LETTER = re.compile(r"(?<![^\W_])[^\W\d_](?![^\W_])")
MONEY = "$\u20ac\u00a3\u20b4"
MINUS = "\u2212\u2013-"
SIGN = re.compile(
    rf"(?<=[^\W_])[#+%{MONEY}]+|(?<=\d)\s+[%{MONEY}]|[#{MONEY}](?=\s*[^\W_])"
    rf"|(?<![^\W_])[+{MINUS}](?=[{MONEY}]?\d)|[<>\u2264\u2265](?=\s*\d)"
)
SPOKEN = re.compile(
    rf"(?:(?<![^\W_])[{MINUS}](?=[{MONEY}]?\d))?[{MONEY}]?"
    rf"\w+(?:(?<=\d)[.,:/{MINUS}]\d\w*)*(?:[#%{MONEY}]|\++)?"
)
SHORT_WORD = 3
CARD_TITLE_WORDS = 3
ENGINE_MODULES = (
    "onnxruntime.capi.onnxruntime_pybind11_state",
    "rapidocr_onnxruntime.utils.infer_engine",
    "rapidocr_onnxruntime.utils.load_image",
    "rapidocr_onnxruntime.utils.process_img",
    "cv2",
)

Row = tuple[str, str, float]


def _normalise(text: str) -> str:
    return "".join(text.lower().split())


def plain(text: str) -> str:
    return "".join(WORDS.findall(text.lower()))


def _signs(text: str) -> list[str]:
    return ["-" if sign in MINUS else sign for sign in map(str.strip, SIGN.findall(text))]


def _is_noise(text: str) -> bool:
    letters = plain(text)
    return not letters or len(letters) + len(_signs(text)) < MIN_CHARACTERS


class OcrFailed(RuntimeError):
    pass


def engine_errors() -> tuple[type[Exception], ...]:
    return tuple(
        value
        for name in ENGINE_MODULES
        for value in vars(import_module(name)).values()
        if isinstance(value, type) and issubclass(value, Exception)
    )


ErrorList = Callable[[], tuple[type[Exception], ...]]


def guarded(engine: Callable, errors: ErrorList) -> Callable:
    def run(path: str):
        try:
            return engine(path)
        except errors() as error:
            raise OcrFailed(f"The text reader failed: {type(error).__name__}") from error

    return run


def loaded(factory: Callable[[], Callable], errors: ErrorList = engine_errors) -> Callable:
    try:
        return factory()
    except errors() as error:
        raise OcrFailed(f"The text reader did not load: {type(error).__name__}") from error


@cache
def default_engine() -> Callable:
    with native_noise_hidden():
        from rapidocr_onnxruntime import RapidOCR

        return lru_cache(maxsize=READ_FRAMES)(guarded(loaded(RapidOCR), engine_errors))


def text_cells(result: list | None) -> list[tuple[float, float, float, str, float]]:
    cells = []
    for box, text, score in result or []:
        if float(score) <= MIN_SCORE:
            continue
        tops = [float(point[1]) for point in box]
        left = min(float(point[0]) for point in box)
        cells.append((min(tops), max(tops), left, text, float(score)))
    return sorted(cells, key=lambda cell: (cell[0] + cell[1]) / 2)


def _table_rows(result: list | None) -> list[list[tuple[float, float, float, str, float]]]:
    rows: list[list[tuple[float, float, float, str, float]]] = []
    for cell in text_cells(result):
        centre = (cell[0] + cell[1]) / 2
        height = cell[1] - cell[0]
        if rows:
            first = rows[-1][0]
            reach = ROW_SHARE * min(height, first[1] - first[0])
            if abs(centre - (first[0] + first[1]) / 2) < reach:
                rows[-1].append(cell)
                continue
        rows.append([cell])
    return rows


def _rows(result: list | None) -> list[Row]:
    rows: list[Row] = []
    seen: set[str] = set()
    for cells in _table_rows(result):
        ordered = sorted(cells, key=lambda cell: cell[2])
        text = CELL_GAP.join(cell[3] for cell in ordered)
        key = _normalise(text)
        if key in seen or _is_noise(text):
            continue
        seen.add(key)
        rows.append((key, text, min(cell[4] for cell in ordered)))
    return rows


def _distinct_frames(
    frames: list[Path], run: Callable, is_card: Callable[[str], bool]
) -> list[tuple[int, list[Row]]]:
    kept: list[tuple[int, list[Row]]] = []
    previous: frozenset[str] | None = None
    for number, frame in enumerate(frames, start=1):
        result, _ = run(str(frame))
        rows = _rows(result)
        keys = frozenset(key for key, _, _ in rows)
        if not rows or keys == previous:
            continue
        previous = keys
        kept.append((number, rows))
    return _uncovered(kept, len(frames), is_card)


def _covered(rows: list[Row], later: list[Row]) -> bool:
    keys = {key for key, _, _ in rows}
    later_keys = {key for key, _, _ in later}
    return len(keys & later_keys) >= COVER_SHARE * len(keys)


def _adds_a_call(rows: list[Row], later: list[Row], is_card: Callable[[str], bool]) -> bool:
    keys = {key for key, _, _ in rows}
    return any(key not in keys and is_card(text) for key, text, _ in later)


def _is_card_title(rows: list[Row]) -> bool:
    if len(rows) != 1 or any(letter.isdigit() for letter in rows[0][1]):
        return False
    return len(WORDS.findall(rows[0][1])) <= CARD_TITLE_WORDS


def _scrolls(rows: list[Row], later: list[Row]) -> bool:
    lost = [
        place
        for place, (_, text, _) in enumerate(rows)
        if not any(_same_text(text, other) for _, other, _ in later)
    ]
    places = {key: place for place, (key, _, _) in enumerate(later)}
    moves = [(at, at - places[key]) for at, (key, _, _) in enumerate(rows) if key in places]
    up = [at for at, move in moves if move > 0]
    down = [at for at, move in moves if move < 0]
    moved = len(up) + len(down)
    if not lost:
        return False
    if len(up) > SCROLL_SHARE * moved:
        return lost[0] < up[0]
    return len(down) > SCROLL_SHARE * moved and lost[-1] > down[-1]


def _uncovered(
    kept: list[tuple[int, list[Row]]], frame_count: int, is_card: Callable[[str], bool]
) -> list[tuple[int, list[Row]]]:
    def is_covered(index: int) -> bool:
        number, rows = kept[index]
        if index + 1 == len(kept) or not _covered(rows, kept[index + 1][1]):
            return False
        if _scrolls(rows, kept[index + 1][1]):
            return False
        content = not (in_end_part(number, frame_count) and _is_card_title(rows))
        return not (content and _adds_a_call(rows, kept[index + 1][1], is_card))

    return [pair for index, pair in enumerate(kept) if not is_covered(index)]


def _headers(kept: list[tuple[int, list[Row]]]) -> set[str]:
    if len(kept) < HEADER_MIN_FRAMES:
        return set()
    counts = Counter(key for _, rows in kept for key, _, _ in rows)
    return {key for key, count in counts.items() if count >= HEADER_SHARE * len(kept)}


def _alike(key: str, other: str) -> bool:
    return key == other or SequenceMatcher(None, key, other).ratio() >= SAME_TEXT


def _one_letter_off(word: str, other: str) -> bool:
    short, whole = sorted((word, other), key=len)
    if len(short) <= SHORT_WORD or len(whole) - len(short) > 1:
        return False
    pairs = enumerate(zip(short, whole, strict=False))
    start = next((place for place, (one, two) in pairs if one != two), len(short))
    return short[start + (len(short) == len(whole)) :] == whole[start + 1 :]


def _same_words(text: str, other: str) -> bool:
    words, others = WORDS.findall(text.lower()), WORDS.findall(other.lower())
    blocks = SequenceMatcher(None, words, others, autojunk=False).get_opcodes()
    changed = [("".join(words[a:b]), "".join(others[c:d])) for _, a, b, c, d in blocks]
    return all(one == two or _one_letter_off(one, two) for one, two in changed)


def _same_text(text: str, other: str) -> bool:
    if NUMBER.findall(text) != NUMBER.findall(other) or _signs(text) != _signs(other):
        return False
    key, other_key = plain(text), plain(other)
    if key == other_key:
        return True
    letters, other_letters = (ONE_LETTER.findall(value.lower()) for value in (text, other))
    return letters == other_letters and _alike(key, other_key) and _same_words(text, other)


def no_card(text: str) -> bool:
    return False


def _same_scene(keys: set[str], previous: set[str]) -> bool:
    if not keys or not previous:
        return False
    small, large = sorted((keys, previous), key=len)
    shared = sum(any(_alike(key, other) for other in large) for key in small)
    return shared >= SCENE_SHARE * len(small)


def read_frames(
    frames: list[Path],
    engine: Callable | None = None,
    is_card: Callable[[str], bool] = no_card,
) -> list[OcrLine]:
    run = engine if engine is not None else default_engine()
    kept = _distinct_frames(frames, run, is_card)
    headers = _headers(kept)
    shown_headers: set[str] = set()
    scene: list[str] = []
    previous: set[str] = set()
    lines: list[OcrLine] = []
    for number, rows in kept:
        keys = {plain(text) for key, text, _ in rows if key not in headers}
        if not _same_scene(keys, previous):
            scene = []
        previous = keys
        earlier = list(scene)
        for key, text, score in rows:
            if key in headers:
                if key in shown_headers:
                    continue
                shown_headers.add(key)
            elif any(_same_text(text, other) for other in earlier):
                continue
            else:
                scene.append(text)
            lines.append(OcrLine(frame=number, text=text, score=score))
    return lines


def _is_spoken(text: str, speech: str) -> bool:
    said = "".join(SPOKEN.findall(text.lower()))
    words = r"\s?".join(map(re.escape, said))
    return re.search(rf"(?<!\S){words}(?!\S)", speech) is not None


def without_subtitles(
    lines: list[OcrLine], transcript: Transcript
) -> tuple[list[OcrLine], int]:
    heard = " ".join(segment.text for segment in transcript.segments)
    speech = " ".join(SPOKEN.findall(heard.lower()))
    spoken = {line.frame for line in lines}
    for line in lines:
        if not _is_spoken(line.text, speech):
            spoken.discard(line.frame)
    kept = [line for line in lines if line.frame not in spoken]
    return kept, len(lines) - len(kept)
