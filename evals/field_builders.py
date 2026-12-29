import random
from typing import Any

from evals.case_builders import build_pack, misspell
from evals.case_data import (
    CAVEATS,
    EXTRA_CAVEATS,
    EXTRA_PRICES,
    EXTRA_PRODUCTS,
    EXTRA_TERMS,
    EXTRA_TIMINGS,
    POOLS,
    PRICES,
    TERM_FORMS,
    TERM_NAMES,
    TERMS,
    TIMINGS,
)

Pick = int | None
Built = tuple[dict[str, Any], dict[str, Any]]


def _choose[T](pool: list[T], extra: list[T], rng: random.Random, pick: Pick) -> T:
    if pick is None:
        return rng.choice(pool)
    return extra[(pick - 1) % len(extra)]


def _product(rng: random.Random, pick: Pick = None) -> tuple[str, list[dict[str, str]]]:
    product = _choose(POOLS["product"], EXTRA_PRODUCTS, rng, pick)
    return product, [{"type": "product", "name": product}]


def _term(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng)
    term = _choose(TERMS, EXTRA_TERMS, rng, pick)
    pack = build_pack(
        index,
        f"Why {product} feels faster",
        "buildnotes",
        "",
        "en",
        [f"{product} uses {term} to cut the wait.", "Try it on your own laptop."],
        [product],
        [],
        ["#explainer"],
    )
    expected = {
        "entities": entities,
        "content_type": "explainer",
        "terms": [{"term": term, "status": "not_defined"}],
    }
    return pack, expected


def _term_form(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng)
    turn = (pick or 1) - 1
    term = TERM_NAMES[turn]
    caption, speech = TERM_FORMS[turn]
    pack = build_pack(
        index,
        caption.format(product=product),
        "buildnotes",
        "",
        "en",
        [line.format(product=product, term=term) for line in speech],
        [product],
        [],
        ["#explainer"],
    )
    expected = {
        "entities": entities,
        "content_type": "explainer",
        "terms": [{"term": term, "status": "not_defined"}],
    }
    return pack, expected


def _spelling(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng, pick)
    wrong = misspell(product, rng)
    pack = build_pack(
        index,
        f"Meet the {product}. Ten percent off this week.",
        "clipdesk",
        "",
        "en",
        [f"The {wrong} is light and fast."],
        [product],
        [],
        ["#product_promo"],
    )
    expected = {"entities": entities, "content_type": "product_promo", "variants": [wrong]}
    return pack, expected


def _correction(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng)
    low, high = _choose(PRICES, EXTRA_PRICES, rng, pick)
    text = f"Correction: the price is {low} dollars, not {high}."
    pack = build_pack(
        index,
        f"{product} costs {high} dollars.",
        "clipdesk",
        "",
        "en",
        [f"Today we try the {product}. It costs {high} dollars."],
        [product],
        ["Nice find", text],
        ["#product_promo"],
    )
    expected = {
        "entities": entities,
        "content_type": "product_promo",
        "comment_note": {"kind": "correction", "text": text},
    }
    return pack, expected


def _caveat(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng)
    caveat = _choose(CAVEATS, EXTRA_CAVEATS, rng, pick)
    pack = build_pack(
        index,
        f"{product} cuts the setup time.",
        "buildnotes",
        "",
        "en",
        [f"{product} cuts the setup time in half.", f"One limit: it works {caveat}."],
        [product],
        [],
        ["#explainer"],
    )
    expected = {"entities": entities, "content_type": "explainer", "caveat": caveat}
    return pack, expected


def _proof(index: int, rng: random.Random, pick: Pick) -> Built:
    product, entities = _product(rng)
    before, after = _choose(TIMINGS, EXTRA_TIMINGS, rng, pick)
    pack = build_pack(
        index,
        f"{product} speed test.",
        "buildnotes",
        "",
        "en",
        ["Here are the test numbers."],
        [f"{product} benchmark", f"Before | {before} seconds", f"After | {after} seconds"],
        [],
        ["#explainer"],
    )
    expected = {
        "entities": entities,
        "content_type": "explainer",
        "proof": "numbers",
        "facts": [f"{before} seconds", f"{after} seconds"],
    }
    return pack, expected


def field_case(index: int, family: str, rng: random.Random, pick: Pick = None) -> Built:
    builders = {
        "term": _term,
        "term_form": _term_form,
        "spelling": _spelling,
        "correction": _correction,
        "caveat": _caveat,
        "proof": _proof,
    }
    return builders[family](index, rng, pick)
