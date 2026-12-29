from collections import Counter
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path

from ocr.read import (
    HEADER_MIN_FRAMES,
    HEADER_SHARE,
    default_engine,
    plain,
    text_cells,
)

MIN_LABELS = 4
MAX_SCENES = 8
SAME_SCENE = 0.5
NEARLY_FULL = 0.85
REPEATED = 0.6
CARD_SHARE = 0.5

Labels = dict[int, frozenset[str]]


def _texts(frames: list[Path], run: Callable) -> dict[int, list[str]]:
    return {
        number: [cell[3] for cell in text_cells(run(str(frame))[0])]
        for number, frame in enumerate(frames, start=1)
    }


def _labels(texts: dict[int, list[str]]) -> Labels:
    return {
        number: frozenset(key for key in map(plain, lines) if key)
        for number, lines in texts.items()
    }


def _no_card(text: str) -> bool:
    return False


def _card_frames(
    texts: dict[int, list[str]], headers: frozenset[str], is_card: Callable[[str], bool]
) -> set[int]:
    return {
        number
        for number, lines in texts.items()
        if any(is_card(line) and plain(line) not in headers for line in lines)
    }


def _headers(labels: Labels) -> frozenset[str]:
    shown = [keys for keys in labels.values() if keys]
    if len(shown) < HEADER_MIN_FRAMES:
        return frozenset()
    counts = Counter(key for keys in shown for key in keys)
    return frozenset(key for key, count in counts.items() if count >= HEADER_SHARE * len(shown))


def _same_scene(first: frozenset[str], second: frozenset[str]) -> bool:
    return len(first & second) >= SAME_SCENE * min(len(first), len(second))


def _scenes(labels: Labels) -> list[list[int]]:
    numbers = [number for number, keys in labels.items() if keys]
    scenes = [[number] for number in numbers[:1]]
    for before, number in pairwise(numbers):
        if _same_scene(labels[before], labels[number]):
            scenes[-1].append(number)
        else:
            scenes.append([number])
    return scenes


def _full_frame(scene: list[int], labels: Labels) -> int:
    most = max(len(labels[number]) for number in scene)
    return max(number for number in scene if len(labels[number]) >= NEARLY_FULL * most)


def _repeated(number: int, chosen: list[int], labels: Labels) -> bool:
    keys = labels[number]
    return any(
        len(keys & labels[other]) >= REPEATED * len(keys)
        for other in chosen
        if (len(labels[other]), other) > (len(keys), number)
    )


def _content(scenes: list[list[int]], cards: set[int]) -> list[list[int]]:
    kept = [[number for number in scene if number not in cards] for scene in scenes]
    return [
        rest
        for rest, scene in zip(kept, scenes, strict=True)
        if len(rest) > CARD_SHARE * len(scene)
    ]


def _largest(sizes: dict[int, int]) -> dict[int, int]:
    ranked = sorted(sizes, key=lambda number: (-sizes[number], number))
    return {number: sizes[number] for number in ranked[:MAX_SCENES]}


def _rich_frames(labels: Labels, cards: set[int]) -> dict[int, int]:
    full = [_full_frame(scene, labels) for scene in _content(_scenes(labels), cards)]
    rich = [number for number in full if len(labels[number]) >= MIN_LABELS]
    return _largest(
        {number: len(labels[number]) for number in rich if not _repeated(number, rich, labels)}
    )


def infographic_frames(
    frames: list[Path],
    engine: Callable | None = None,
    is_card: Callable[[str], bool] = _no_card,
) -> dict[int, str]:
    if not frames:
        return {}
    texts = _texts(frames, engine if engine is not None else default_engine())
    labels = _labels(texts)
    headers = _headers(labels)
    cards = _card_frames(texts, headers, is_card)
    chosen = _rich_frames({number: keys - headers for number, keys in labels.items()}, cards)
    chosen = chosen or _rich_frames(labels, cards)
    if not any(_same_scene(headers, labels[number]) for number in chosen):
        still = {number: keys & headers for number, keys in labels.items()}
        chosen = _largest(_rich_frames(still, cards) | chosen)
    return {number: "\n".join(texts[number]) for number in sorted(chosen)}
