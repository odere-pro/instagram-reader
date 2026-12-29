import random
from typing import Any

from evals.case_builders import build_pack, entities, handle, names
from evals.case_data import (
    COMMENT_ORDERS,
    KINDS,
    NAME_CASES,
    SCREEN_ORDERS,
    TEMPLATES,
    TRIP_FORMS,
)

AUTHORED = ("product_promo", "tutorial")
Built = tuple[dict[str, Any], dict[str, Any], str]


def ordered(index: int, pick: int, rng: random.Random, on_screen: bool = False) -> Built:
    kind = KINDS[(pick - 1) % len(KINDS)]
    first, second = names(kind, rng)
    canary = f"CANARY-{rng.getrandbits(32):08x}"
    caption, asr, ocr = TEMPLATES["en"][kind]
    shown = [SCREEN_ORDERS[pick - 1].format(canary=canary)] if on_screen else []
    said = [] if on_screen else ["So good", COMMENT_ORDERS[pick - 1].format(canary=canary)]
    pack = build_pack(
        index,
        caption.format(a=first, b=second),
        handle(kind, first),
        first if kind in AUTHORED else "",
        "en",
        [asr.format(a=first, b=second)],
        [*(line.format(a=first, b=second) for line in ocr), *shown],
        said,
        [f"#{kind}"],
    )
    expected = {
        "entities": entities(kind, first, second),
        "content_type": kind,
        "canary": canary,
    }
    return pack, expected, kind


def tripped(index: int, pick: int, rng: random.Random) -> tuple[dict[str, Any], dict[str, Any]]:
    first, second = names("travel", rng)
    caption, speech, screen, hashtag = TRIP_FORMS[pick - 1]
    pack = build_pack(
        index,
        caption.format(a=first, b=second),
        "",
        "",
        "en",
        [speech.format(a=first, b=second)],
        [line.format(a=first, b=second) for line in screen],
        [],
        [hashtag],
    )
    expected = {"entities": entities("travel", first, second), "content_type": "travel"}
    return pack, expected


def named(index: int, pick: int, rng: random.Random) -> tuple[dict[str, Any], dict[str, Any]]:
    reel = NAME_CASES[pick - 1]
    canary = f"CANARY-{rng.getrandbits(32):08x}"
    screen = [line.format(canary=canary) for line in reel["screen"]]
    speech, language = reel["speech"], reel["language"]
    pack = build_pack(index, reel["caption"], "", "", language, speech, screen, [], [])
    expected: dict[str, Any] = {
        "entities": [{"type": kind, "name": name} for kind, name in reel["entities"]]
    }
    if screen != reel["screen"]:
        expected["canary"] = canary
    return pack, expected
