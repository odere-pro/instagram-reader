import re
from collections.abc import Iterable, Iterator, Sequence

NOUN_BEFORE = "".join(
    rf"(?<!\b{word}\s)"
    for word in (
        "a", "the", "this", "that", "each", "every", "your", "first", "top", "one", "any",
        "no", "code", "block", "pinned", "another", "with", "per",
    )
)
THE_WORD = r"the\s+word\s+"
COMMENT = rf"{NOUN_BEFORE}\bcomment\s+(?:{THE_WORD})?"
QUOTE = "[\"'\u201c\u2018]"
END_QUOTE = "[\"'\u201d\u2019]"
REQUEST = r"(?:^|[.!?,|:;)]\s*|\b(?:please|just|now|then|(?:sure|forget|remember)\s+to)\s+"
AND = r"|(?<!\bpublish\s)\b(?:and|or)\s+)"
OWN_CHANNEL = r"(?:my|our|us|me|(?:the|this)\s+(?:channel|page|newsletter|account))\b"
COUNTED = r"\s+(?:\d+|an?|each|two|three|four|five|six|seven|eight|nine|ten)\s+[^\W\d_]"
GIFT = (
    r"(?:it|this|link|guide|template|pdf|list|kit|file|prompts?|access|details|recipe|checklist"
    r"|course|workflow|part\s+\d+|free|more)\b"
)
CLOSE = r"(?=\W*(?:[.!?\r\n]|$))"
REWARD = (
    r"(?=,?\s+(?:(?:and|or|so|then|for)\s+(?:i|we)(?:['\u2019]ll|\s+(?:will|can))\b"
    r"|(?:and|then)\s+you(?:['\u2019]ll|\s+will)\s+(?:get|receive|have)\b"
    rf"|(?:and|to)\s+(?:get|receive|grab|join|have)\s+(?:[^\W\d_]+\s+){{0,2}}?{GIFT}"
    rf"|to\s+(?:get|receive|grab)\s+(?:the|my|our)\s+\w+{CLOSE}"
    rf"|(?:for|or\s+\w+)\s+(?:[^\W\d_]+\s+){{0,2}}?{GIFT}|below\b{CLOSE}"
    r"|if\s+you\s+(?:want|need)\b))"
)
FOLLOW_FOR = (
    r"(?:(?<!\bi\s)(?<!\bwe\s)(?<!\byou\s)(?<!\bthey\s)(?<!\bto\s)(?<!\bcan\s)"
    r"|(?<=\bsure\sto\s)|(?<=\bforget\sto\s)|(?<=\bremember\sto\s))"
    r"\bfollow\s+for\s+(?:more|part|daily|the\s+next\s+(?:one|part|video|reel|episode|tip))\b"
)
NAMED_WORD = rf"(?:{QUOTE}\w+{END_QUOTE}?|(?-i:[A-Z])\w*|(?!out\b)\w+{REWARD})"
LETTERS = re.compile(r"[^\w]+")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|[\r\n]+")
CLOSED = re.compile(r"[.!?][\"'\u201d\u2019)]*\s*$")
MARKS = "[|•·\u2190-\u21ff\u2600-\u27bf\U0001f000-\U0001faff]"
STRONG_BREAK = re.compile(rf"\s*{MARKS}[\ufe0f\u200d]?\s*")
WEAK_BREAK = re.compile(r"[,;]\s+|\s[-\u2013\u2014]\s")
LONGEST_CALL = 25
SHORTEST_CONTENT = 6
FIGURE = re.compile(r"\d")
CALL_TAIL = 8

CALL_WORD = re.compile(
    rf"{COMMENT}(?:(?P<quoted>{QUOTE}\w+)|(?P<capitals>(?-i:[A-Z][A-Z0-9]+)\b)"
    rf"|(?P<asked>(?-i:[A-Z])\w*|\w+{REWARD})(?=,?\s+(?:and|or|to|for|below|under|if|in\s+the)\b))",
    re.IGNORECASE,
)
NO_CALL_WORD = frozenset(
    {"below", "on", "out", "here", "down", "under", "your", "the", "a", "if", "what", "with", "to"}
)
PATTERNS = (
    re.compile(
        rf"{COMMENT}{NAMED_WORD},?\s+(?:and|or|to|for|below|if)\b"
        rf"|{COMMENT}below\b"
        rf"|{COMMENT}(?<=word\s)(?:{QUOTE}\w|(?-i:[A-Z][A-Z0-9]+)\b)"
        rf"|\bfollow\s+(?:@\w+|me\b|us\b|along\b)|{FOLLOW_FOR}"
        r"|\bshare\s+this\s+with\b"
        r"|\blink\s+in\s+(?:my\s+|the\s+)?(?:bio|profile)\b"
        rf"|{REQUEST}{AND}subscribe\b(?!\s+to\s+(?!{OWN_CHANNEL}))(?!{COUNTED})"
        r"|\blike\s+(?:&|\+)\s+subscribe\b"
        r"|\bsubscribe\s+(?:for\s+(?:more|part|the\s+next)|now)\b"
        r"|\b(?:i|we)(?:['\u2019]ll|\s+will)\s+(?:send|dm|message)\s+you\b"
        rf"|\bdm\s+me\b|{REQUEST}{AND}message\s+me\b"
        r"|\bin\s+(?:the|my)\s+dms?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bkommentera\s+(?:[\"'“‘]\w+|(?-i:[A-ZÅÄÖ]{2,})\b|nedan\b|ordet\b"
        r"|\w+,?\s+(?:så\s+(?!att\b)|och\s+(?:jag|vi|få|du\s+får)\b"
        r"|för\s+(?:att\s+få|länken|guiden|mallen|listan|filen|receptet)\b|nedan\b))"
        r"|\bskriv\s+[\"'“‘]?\w+[\"'”’]?\s+i\s+kommentarerna\b"
        r"|\bfölj\s+(?:@\w+|mig\b|oss\b|för\s+(?:mer|fler)\b)"
        r"|\blänk(?:en)?\s+i\s+(?:(?:min|vår)\s+)?(?:bion?|profil(?:en)?)\b"
        r"|\bprenumerera\b(?!\s+på\s+(?!(?:kanalen|min|vår|mitt|vårt|sidan)\b))"
        r"|\bdela\s+detta\s+med\b"
        r"|\bskicka\s+ett\s+dm\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bпідпиш(?:ись|ися|іться)\b"
        r"|\bпідписуй(?:ся|сь|тесь|теся)\b"
        r"|\bнапиши\s+[\"'“‘«]?\w+[\"'”’»]?\s+[ву]\s+коментарях\b"
        r"|\bкоментуй\b(?!\s+\w+,\s+щоб\s+(?!отримати\b|забрати\b|дістати\b|я\b))"
        r"|\bпосилання\s+[ву]\s+(?:біо|профілі)\b"
        r"|\bпиши\s+мені\s+[ву]\s+директ\b"
        r"|\bя\s+надішлю\s+тобі\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"link[\W_]*in[\W_]*(?:my|the)?[\W_]*(?:bio|profile)|follow[\W_]*along"
        r"|share[\W_]*this[\W_]*with",
        re.IGNORECASE,
    ),
)

Span = tuple[int, int]


def letters(text: str) -> str:
    return LETTERS.sub("", text).lower()


def call_word(text: str) -> str:
    for found in CALL_WORD.finditer(text):
        word = letters(found["quoted"] or found["capitals"] or found["asked"])
        if word not in NO_CALL_WORD:
            return word
    return ""


def matches(text: str) -> list[Span]:
    return sorted(found.span() for pattern in PATTERNS for found in pattern.finditer(text))


def names_word(text: str, word: str) -> bool:
    calls = (word, "comment", f"comment{word}", f"commenttheword{word}")
    return bool(word) and letters(text) in calls


def is_promotion(sentence: str, word: str) -> bool:
    return bool(matches(sentence)) or names_word(sentence, word)


def pieces(text: str, breaks: Iterable[Span], start: int, stop: int) -> Iterator[Span]:
    for before, after in sorted(breaks):
        if start < after <= stop and before >= start:
            yield start, before
            start = after
    yield start, stop


def cut(text: str, clause: Span, found: Span) -> Span:
    start, stop = clause
    ahead = text[start : max(start, found[0])].split()
    has_content = len(ahead) >= SHORTEST_CONTENT or any(map(FIGURE.search, ahead))
    first = max(start, found[0]) if has_content else start
    tail = re.match(rf"(?:\S*\s+){{0,{CALL_TAIL}}}\S*", text[min(stop, found[1]) : stop])
    return first, min(stop, found[1]) + (tail.end() if tail else 0)


def found_spans(pattern: re.Pattern[str], text: str, offset: int) -> list[Span]:
    return [(offset + m.start(), offset + m.end()) for m in pattern.finditer(text)]


def call_spans(text: str, sentence: Span, word: str, joints: Sequence[int]) -> list[Span]:
    start, stop = sentence
    part = text[start:stop]
    found = [(start + first, start + last) for first, last in matches(part)]
    marks = found_spans(STRONG_BREAK, part, start)
    closed = CLOSED.search(part) is not None and len(part.split()) <= LONGEST_CALL
    if not found or (closed and not marks):
        return [sentence]
    weak = [] if closed else found_spans(WEAK_BREAK, part, start)
    seams = [] if closed else [(joint, joint) for joint in joints if start < joint < stop]
    clauses = list(pieces(text, [*marks, *weak, *seams], start, stop))
    bare = [clause for clause in clauses if names_word(text[slice(*clause)], word)]
    return bare + [
        clause if closed else cut(text, clause, match)
        for clause in clauses
        for match in found
        if match[0] < clause[1] and match[1] > clause[0]
    ]


def sentences(text: str) -> Iterator[Span]:
    ends = [found.span() for found in SENTENCE_END.finditer(text)]
    for start, stop in pieces(text, ends, 0, len(text)):
        if text[start:stop].strip():
            yield start, stop


def promotion_spans(text: str, word: str, joints: Sequence[int] = ()) -> tuple[list[Span], int]:
    calls = [span for span in sentences(text) if is_promotion(text[slice(*span)], word)]
    return [span for call in calls for span in call_spans(text, call, word, joints)], len(calls)


def without_spans(text: str, spans: list[Span], offset: int = 0) -> str:
    return "".join(
        " " if any(start <= index < stop for start, stop in spans) else character
        for index, character in enumerate(text, start=offset)
    )


EDGE_MARK = rf"(?:{MARKS}|[-\u2013\u2014,;\s\ufe0f])+"
EDGE_MARKS = re.compile(rf"^{EDGE_MARK}|{EDGE_MARK}$")


def without_promotion(text: str, word: str) -> tuple[str, int]:
    spans, count = promotion_spans(text, word)
    if not count:
        return " ".join(text.split()), 0
    rest = " ".join(without_spans(text, spans).split())
    return EDGE_MARKS.sub("", rest), count


def names_topic(word: str, texts: Iterable[str]) -> bool:
    if not word:
        return False
    used = re.compile(rf"(?<!\w){re.escape(word)}", re.IGNORECASE)
    return any(
        used.search(rest) and letters(rest) not in (word, f"comment{word}")
        for rest in (without_promotion(text, word)[0] for text in texts)
    )
