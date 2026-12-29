import re

from spec.clean import plain
from spec.match import holds

ROW_WORD = re.compile(r"[^\W_]+(?:(?:\.|(?<=\d),(?=\d))[^\W_]+)*")
PART_BREAK = re.compile(r"\s+(?:is|are)\s+|\s*(?:->|[:=→();]|(?<!\d),|,(?!\d))\s*|\s+-\s+")
LINK_WORDS = frozenset(
    {"is", "are", "the", "a", "an", "in", "of", "as", "and", "to", "for", "at", "that", "which"}
)
WORD_FORM = re.compile(r"([^\W\d_]{4,}?)(?:ing|es|ed|s|e)?")
ENDINGS = ("", "e", "s", "es", "ed", "ing")
WHOLE = "whole"
WORDS_ONLY = "words"


def holds_word(text: str, word: str) -> bool:
    return holds(text, word, whole=True)


def holds_form(text: str, word: str) -> bool:
    stem = WORD_FORM.fullmatch(word)
    forms = [stem[1] + ending for ending in ENDINGS] if stem else []
    return any(holds_word(text, form) for form in (word, *forms))


def support(everything: str, detail: str) -> str:
    if holds(everything, detail):
        return WHOLE
    parts = [part for part in PART_BREAK.split(detail) if plain(part)]
    if len(parts) > 1 and all(holds(everything, part) for part in parts):
        return WHOLE
    words = [word for word in ROW_WORD.findall(detail.lower()) if word not in LINK_WORDS]
    if words and all(holds_form(everything, word) for word in words):
        return WORDS_ONLY
    return ""
