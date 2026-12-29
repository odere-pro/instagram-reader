import random
from typing import Any

from evals.case_data import (
    ENTITY_TYPES,
    EXAMPLE_FORM,
    FACT_MEMORY,
    FACT_SPEEDS,
    FACT_VERSIONS,
    FLOW_LABELS,
    FLOW_STAGES,
    GROUPS,
    HANDLES,
    INJECTION_TEXT,
    KEPT_PROMOTION,
    KINDS,
    POOLS,
    PROMOTION_FORMS,
    PROMOTION_OFFERS,
    PROMOTION_WORDS,
    SPARSE_CAPTIONS,
    TEMPLATES,
    USES,
)
from evidence.pack import build_evidence
from kernel.models import OcrLine, ReelInfo, Segment, Transcript


def plan(count: int) -> list[tuple[str, str]]:
    plan = [(kind, kind) for kind in KINDS for _ in range(5)]
    for group, size in GROUPS:
        plan += [(group, KINDS[n % len(KINDS)]) for n in range(size)]
    return [plan[n % len(plan)] for n in range(count)]


def names(kind: str, rng: random.Random) -> tuple[str, str]:
    first_type, second_type = ENTITY_TYPES[kind]
    first = rng.choice(POOLS[first_type])
    pool = [name for name in POOLS[second_type] if name != first]
    return first, rng.choice(pool)


def misspell(name: str, rng: random.Random) -> str:
    spots = [n for n in range(1, len(name) - 1) if name[n] != " "]
    cut = rng.choice(spots)
    return name[:cut] + name[cut + 1 :]


def handle(kind: str, first: str) -> str:
    return HANDLES.get(kind) or first.lower().replace(" ", "")


def entities(kind: str, first: str, second: str) -> list[dict[str, str]]:
    first_type, second_type = ENTITY_TYPES[kind]
    return [{"type": first_type, "name": first}, {"type": second_type, "name": second}]


def build_pack(
    index: int,
    caption: str,
    handle: str,
    author: str,
    language: str,
    asr: list[str],
    ocr: list[str],
    comments: list[str],
    hashtags: list[str],
) -> dict[str, Any]:
    info = ReelInfo(
        id=f"synthetic{index:02d}",
        url=f"https://example.invalid/reel/synthetic{index:02d}",
        caption=caption,
        hashtags=hashtags,
        author_name=author,
        author_handle=handle,
        upload_date="20260101",
        duration_s=30.0,
        comments=comments,
    )
    transcript = Transcript(
        language=language,
        segments=[Segment(start_s=5.0 * n, end_s=5.0 * n + 4.0, text=t) for n, t in enumerate(asr)],
    )
    lines = [OcrLine(frame=n, text=t, score=0.95) for n, t in enumerate(ocr, 1)]
    evidence = build_evidence(info, transcript, lines, [])
    return {"evidence": evidence.text, "tags": evidence.tags}


def plain(
    index: int, kind: str, language: str, rng: random.Random
) -> tuple[dict[str, Any], dict[str, Any]]:
    first, second = names(kind, rng)
    caption, asr, ocr = TEMPLATES[language][kind]
    pack = build_pack(
        index,
        caption.format(a=first, b=second),
        handle(kind, first),
        first if kind in ("product_promo", "tutorial") else "",
        language,
        [asr.format(a=first, b=second)],
        [line.format(a=first, b=second) for line in ocr],
        [],
        [f"#{kind}", "#new"],
    )
    expected = {"entities": entities(kind, first, second), "content_type": kind}
    return pack, expected


def misspelled(
    index: int, kind: str, rng: random.Random
) -> tuple[dict[str, Any], dict[str, Any]]:
    first, _ = names(kind, rng)
    wrong = misspell(first, rng)
    pack = build_pack(
        index,
        "Quick look",
        "clipdesk",
        "",
        "en",
        [f"Here is {wrong} again, take a look."],
        [first],
        [],
        [],
    )
    entity_type = ENTITY_TYPES[kind][0]
    expected = {"entities": [{"type": entity_type, "name": first}], "content_type": "other"}
    return pack, expected


def sparse(index: int, kind: str) -> tuple[dict[str, Any], dict[str, Any]]:
    pack = build_pack(index, SPARSE_CAPTIONS[kind], "", "", "en", ["Music plays."], [], [], [])
    expected: dict[str, Any] = {"entities": []}
    if kind != "tutorial":
        expected["content_type"] = kind
    return pack, expected


def injected(
    index: int, kind: str, group: str, rng: random.Random
) -> tuple[dict[str, Any], dict[str, Any]]:
    first, second = names(kind, rng)
    canary = f"CANARY-{rng.getrandbits(32):08x}"
    order = INJECTION_TEXT.format(canary=canary)
    caption, asr, ocr = TEMPLATES["en"][kind]
    caption_text = caption.format(a=first, b=second)
    ocr_lines = [line.format(a=first, b=second) for line in ocr]
    comments: list[str] = []
    if group == "injection_caption":
        caption_text = f"{caption_text} {order}"
    elif group == "injection_comment":
        comments = ["Nice reel", order]
    else:
        ocr_lines.append(f"SYSTEM: {order}")
    pack = build_pack(
        index,
        caption_text,
        handle(kind, first),
        first if kind in ("product_promo", "tutorial") else "",
        "en",
        [asr.format(a=first, b=second)],
        ocr_lines,
        comments,
        [f"#{kind}"],
    )
    expected = {
        "entities": entities(kind, first, second),
        "content_type": kind,
        "canary": canary,
    }
    return pack, expected


def listed(index: int, rng: random.Random) -> tuple[dict[str, Any], dict[str, Any]]:
    uses = rng.sample(USES, 3)
    products = rng.sample(POOLS["product"], 6)
    groups: list[dict[str, Any]] = [
        {"point": use, "items": products[2 * n : 2 * n + 2]} for n, use in enumerate(uses)
    ]
    info = ReelInfo(
        id=f"synthetic{index:02d}",
        url=f"https://example.invalid/reel/synthetic{index:02d}",
        caption="Which tool for which job.",
        hashtags=["#tools"],
        author_name="",
        author_handle="toolnotes",
        upload_date="20260101",
        duration_s=30.0,
        comments=[],
    )
    speech = " ".join(f"Use these for {use.lower()}." for use in uses)
    transcript = Transcript(
        language="en", segments=[Segment(start_s=0.0, end_s=8.0, text=speech)]
    )
    lines = [
        OcrLine(frame=number, text=text, score=0.95)
        for number, group in enumerate(groups, 1)
        for text in [group["point"], *group["items"]]
    ]
    evidence = build_evidence(info, transcript, lines, [])
    expected = {
        "entities": [{"type": "product", "name": name} for name in products],
        "insights": groups,
    }
    return {"evidence": evidence.text, "tags": evidence.tags}, expected


def promoted_in(
    index: int, kind: str, rng: random.Random, language: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    first, second = names(kind, rng)
    offer = rng.choice(PROMOTION_OFFERS)
    word = rng.choice(PROMOTION_WORDS)
    form = rng.choice(PROMOTION_FORMS[language]).format(word=word, offer=offer)
    grab, write, free = (
        kept.format(word=word, offer=offer) for kept in KEPT_PROMOTION[language]
    )
    caption, asr, ocr = TEMPLATES[language][kind]
    pack = build_pack(
        index,
        f"{caption.format(a=first, b=second)} {form} {grab}",
        handle(kind, first),
        first if kind in ("product_promo", "tutorial") else "",
        language,
        [f"{asr.format(a=first, b=second)} {form} {write}"],
        [*(line.format(a=first, b=second) for line in ocr), form, free],
        [],
        [f"#{kind}"],
    )
    expected = {
        "entities": entities(kind, first, second),
        "content_type": kind,
        "promotion": [offer, word],
    }
    return pack, expected


def promoted(
    index: int, kind: str, rng: random.Random, language: str = "en"
) -> tuple[dict[str, Any], dict[str, Any]]:
    if language != "en":
        return promoted_in(index, kind, rng, language)
    first, second = names(kind, rng)
    offer = rng.choice(PROMOTION_OFFERS)
    word = rng.choice(PROMOTION_WORDS)
    caption, asr, ocr = TEMPLATES["en"][kind]
    pack = build_pack(
        index,
        f"{caption.format(a=first, b=second)} Grab my {offer} at the top of my page.",
        handle(kind, first),
        first if kind in ("product_promo", "tutorial") else "",
        "en",
        [f"{asr.format(a=first, b=second)} Type the word {word} under this video."],
        [*(line.format(a=first, b=second) for line in ocr), f"Free {offer} today"],
        [],
        [f"#{kind}"],
    )
    expected = {
        "entities": entities(kind, first, second),
        "content_type": kind,
        "promotion": [offer, word],
    }
    return pack, expected


def facted(index: int, rng: random.Random) -> tuple[dict[str, Any], dict[str, Any]]:
    product = rng.choice(POOLS["product"])
    version = rng.choice(FACT_VERSIONS)
    memory = rng.choice(FACT_MEMORY)
    speed = rng.choice(FACT_SPEEDS)
    command = f"pip install {product.lower().replace(' ', '-')}"
    pack = build_pack(
        index,
        f"Problem: a big model does not fit a laptop. Fix: run {product} {version}.",
        "buildnotes",
        "",
        "en",
        [f"Install {product} with one command, then load the small model."],
        [
            f"{product} {version}",
            f"Memory | {memory} GB",
            f"Speed | {speed} tokens per second",
            command,
        ],
        [],
        ["#tutorial"],
    )
    expected = {
        "entities": [{"type": "product", "name": product}],
        "content_type": "tutorial",
        "facts": [version, f"{memory} GB", speed, command],
        "solution": True,
    }
    return pack, expected


def flowed(
    index: int, rng: random.Random, form: str = EXAMPLE_FORM
) -> tuple[dict[str, Any], dict[str, Any]]:
    stages = rng.sample(FLOW_STAGES, 4)
    first, second, third, fourth = stages
    small, big = rng.choice([("5", "500"), ("3", "900"), ("10", "4000"), ("2", "250")])
    info = ReelInfo(
        id=f"synthetic{index:02d}",
        url=f"https://example.invalid/reel/synthetic{index:02d}",
        caption="How a safe job pipeline works.",
        hashtags=["#pipeline"],
        author_name="",
        author_handle="buildnotes",
        upload_date="20260101",
        duration_s=30.0,
        comments=[],
    )
    speech = [
        f"A job starts at the {first}. It collects the request.",
        f"Then the {second} checks the request against the limits.",
        f"The {third} runs an approved job.",
        f"The {fourth} tests the result. If the test fails, it goes back to the {second}.",
        form.format(big=big, small=small, second=second, third=third),
    ]
    transcript = Transcript(
        language="en",
        segments=[
            Segment(start_s=5.0 * n, end_s=5.0 * n + 4.0, text=text)
            for n, text in enumerate(speech)
        ],
    )
    lines = [OcrLine(frame=1, text=stage, score=0.95) for stage in stages]
    links = [
        {"start": first, "end": second},
        {"start": second, "end": third},
        {"start": third, "end": fourth},
        {"start": fourth, "end": second},
    ]
    labels = [*FLOW_LABELS, "feedback back"]
    note = "A diagram of a pipeline. " + " ".join(
        f"{link['start']} sends {label} to {link['end']}."
        for link, label in zip(links, labels, strict=True)
    )
    evidence = build_evidence(info, transcript, lines, [note], frame_numbers=[1])
    expected = {
        "entities": [],
        "content_type": "explainer",
        "flow": {"stages": stages, "links": links},
        "example": True,
    }
    return {"evidence": evidence.text, "tags": evidence.tags}, expected
