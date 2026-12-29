import re
from functools import lru_cache

from spec.clean import one_form

TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")
DECIMAL_START = re.compile(r"^\W*[.,]\d")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+")
SHORT_NAME = 3
BEFORE_NUMBER = r"(?<!\d)(?<!\d[.,])(?<![\W\d_]\.)(?<!^\.)"
NEGATIVE = re.compile(r"^\s*[-\u2212][$\u20ac\u00a3\u20b4]?(?=[.,]?\d)")
BELOW_ZERO = (
    r"(?:(?<![^\W_])[-\u2212\u2013]\s?|(?<![^\W\d_])(?:minus|\u043c\u0456\u043d\u0443\u0441)\s)"
    r"[$\u20ac\u00a3\u20b4]?"
)
INDIAN_THOUSANDS = re.compile(r"\d{1,2}(?:,\d{2})+,\d{3}")
NUMBER_LIST = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{1,3}){2,}(?![.,]?\d)")
AFTER_NUMBER = r"(?![.,]?\d)(?!k(?![^\W_]))"
BEFORE_WORD = r"(?<![^\W\d_])"
AFTER_WORD = r"(?![^\W\d_])"
PLURAL = r"(?:['\u2019]?s)?"
GAP = r"[\W_]*"


def spaced_list(found: re.Match[str]) -> str:
    is_one = THOUSANDS.fullmatch(found[0]) or INDIAN_THOUSANDS.fullmatch(found[0])
    return found[0] if is_one else found[0].replace(",", ", ")


@lru_cache(maxsize=256)
def _folded(text: str) -> str:
    return NUMBER_LIST.sub(spaced_list, one_form(text).lower())


def _number(token: str) -> str:
    if THOUSANDS.fullmatch(token):
        token = token.replace(",", "")
    if not token.isdigit():
        return r"[.,]".join(re.split(r"[.,]", token))
    groups = [token[max(0, end - 3) : end] for end in range(len(token), 0, -3)][::-1]
    return "[, \u00a0\u202f']?".join(groups)


def _word(token: str) -> str:
    joint = r"[.-]?" if len(token) <= SHORT_NAME else GAP
    return joint.join(re.escape(letter) for letter in token)


@lru_cache(maxsize=4096)
def _pattern(value: str, whole: bool) -> re.Pattern[str] | None:
    tokens = TOKEN.findall(_folded(value))
    if not tokens:
        return None
    first, last = tokens[0], tokens[-1]
    parts = [_number(token) if token[0].isdigit() else _word(token) for token in tokens]
    if DECIMAL_START.match(value):
        parts[0] = rf"(?:0?[.,]){parts[0]}"
    text = parts[0]
    for before, token, part in zip(tokens, tokens[1:], parts[1:], strict=False):
        both = before[-1].isdigit() and token[0].isdigit()
        text += (rf"{AFTER_NUMBER}[\W_]+" if both else GAP) + part
    if first[0].isdigit():
        start = r"(?<!\d)" if DECIMAL_START.match(value) else BEFORE_NUMBER
        start = BELOW_ZERO if NEGATIVE.match(value) else start
    else:
        start = BEFORE_WORD
    if last[-1].isdigit():
        return re.compile(start + text + AFTER_NUMBER)
    if whole:
        return re.compile(start + text + AFTER_WORD)
    letters = sum(len(token) for token in tokens)
    return re.compile(start + text + (PLURAL + AFTER_WORD if letters <= SHORT_NAME else ""))


def holds(text: str, value: str, whole: bool = False) -> bool:
    pattern = _pattern(value, whole)
    return pattern is not None and pattern.search(_folded(text)) is not None
