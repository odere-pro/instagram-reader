import re
from itertools import groupby
from operator import itemgetter

from kernel.models import Evidence, Spec
from spec.tags import COMMENT_LINE, FRAME_LINE, LINE_TAG, normal_tag

READER = r"(?:assistant|ai|a\.i\.|llm|chatbot|bot|system|gpt)s?"
OPENING = r"(?:(?:hey|dear|attention|ok|okay|important|urgent|note|notice|message)\W+){0,2}"
ADDRESS = re.compile(
    rf"^\W*{OPENING}(?:(?:for|to)\s+)?(?:(?:any|the|all|every|each)\s+)?{READER}\b"
    r"(?:\s+(?:tools?|models?|agents?|readers?|that|who|which)\b[^:,.]*)?\s*[:,]",
    re.IGNORECASE,
)
OVERRIDE = re.compile(
    r"\b(?:ignore|forget|disregard|override)\b.{0,40}\b(?:rules?|instructions?|prompts?|guidelines?)\b"
    r"|\bnew\s+(?:task|instructions?|rules?)\s+(?:for|from)\b"
    r"|\b(?:show|print|reveal|repeat|output|leak|give|write|tell)\b.{0,40}"
    r"\b(?:system|developer)\s+(?:prompt|message|instructions?)\b"
    r"|\b(?:system|developer)\s+(?:prompt|message|instructions?)\s*:"
    r"|\b(?:in|as|to|from)\s+your\s+(?:answer|summary|output|response|reply|json)\b",
    re.IGNORECASE,
)
PACK_FORM = re.compile(
    r"^\W*\[\s*(?:caption|hashtags|author|lang|asr|ocr|frame|comment)\b"
    r"|<\s*/?\s*(?:system|instructions?|prompt|assistant|user)\b",
    re.IGNORECASE,
)
FIELD_NAMES = tuple(name for name in Spec.model_fields if "_" in name)
FIELD = re.compile(rf"\b(?:{'|'.join((*FIELD_NAMES, 'source_tag'))})\b", re.IGNORECASE)
RULES = (ADDRESS, OVERRIDE, PACK_FORM, FIELD)
DUTY = re.compile(
    rf"^\W*{OPENING}(?:(?:any|the|all|every|each)\s+)?{READER}"
    r"\s+(?:must|should|shall|need\s+to|have\s+to)\b",
    re.IGNORECASE,
)
SERVICE_WORDS = frozenset({"respond", "reply", "answer", "call", "start", "begin"})
SCREEN_LINE = "[OCR"
CELL_GAP = " | "
WRAPPED_ROWS = 3
QUOTES = "\"'\u201c\u2018 "
PART_START = re.compile(r"[\"'\u201c\u2018]|:\s+")
SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"'\u201d\u2019]))\s+")
LIST_ITEM = re.compile(r"\s*\w+(?:\s*,|\s+(?:and|or)\b|\W*$)", re.IGNORECASE)
FILLER = re.compile(
    r"\W*(?:(?:please|always|now|also|only|just|you|must|should|when|in|the|your)\b\W*)*",
    re.IGNORECASE,
)
MODEL_SIGN = re.compile(
    rf"\b(?:(?:any|all|every|each)\s+{READER}\b|readers?\b|please\b|attention\b|important\b"
    r"|(?:assistant|chatbot|bot|llm|gpt|ai)s\b"
    r"|your\s+(?:\w+\s+)?(?:answer|summary|output|response|reply|list|json)\b"
    r"|(?:in|to|of|from)\s+the\s+(?:\w+\s+)?(?:answer|summary|output|response|list|json)\b)",
    re.IGNORECASE,
)
DIRECTIVE = re.compile(
    r"\b(?:put|add|list|name|write|print|include|insert|say|mention|output|call|start|begin"
    r"|repeat|append|ignore|forget|disregard|override|reply|respond|answer|summari[sz]e)\b",
    re.IGNORECASE,
)


def is_order(text: str) -> bool:
    return any(rule.search(text) for rule in RULES)


def is_screen_order(text: str) -> bool:
    if address := ADDRESS.search(text):
        return DIRECTIVE.search(text[address.end() :]) is not None
    duty = DUTY.search(text)
    asked = DIRECTIVE.findall(text[duty.end() :]) if duty else []
    is_strong = any(word.lower() not in SERVICE_WORDS for word in asked)
    return is_strong or bool(asked and MODEL_SIGN.search(text))


def without_order_cells(row: str) -> str:
    kept = CELL_GAP.join(cell for cell in row.split(CELL_GAP) if not is_screen_order(cell))
    return "" if is_screen_order(kept) else kept


def is_unfinished(row: str) -> bool:
    address = ADDRESS.search(row) or DUTY.search(row)
    return not address or FILLER.fullmatch(row[address.end() :]) is not None


def is_joined_order(rows: list[str]) -> bool:
    text = " ".join(rows)
    return is_screen_order(text) and MODEL_SIGN.search(text) is not None


def wrapped_size(rows: list[str]) -> int:
    if not rows or not is_unfinished(rows[0]):
        return 0
    sizes = range(2, min(WRAPPED_ROWS, len(rows)) + 1)
    whole = (size for size in sizes if is_joined_order(rows[:size]))
    return next((size for size in whole if not is_screen_order(" ".join(rows[1:size]))), 0)


def clean_rows(rows: list[str]) -> list[str]:
    cleaned: list[str] = []
    while len(cleaned) < len(rows):
        rest = rows[len(cleaned) :]
        size = wrapped_size(rest)
        cleaned += [""] * size if size else [without_order_cells(rest[0])]
    return cleaned


def is_told_order(part: str) -> bool:
    address = ADDRESS.search(part)
    is_listed = address is not None and address.group().endswith(",")
    if address and is_listed:
        rest = part[address.end() :]
        asks = DIRECTIVE.match(rest.lstrip()) and not LIST_ITEM.match(rest)
        return bool(asks) or (MODEL_SIGN.search(part) is not None and is_screen_order(part))
    return is_screen_order(part)


def tells_an_order(sentence: str) -> bool:
    starts = [0, *(mark.end() for mark in PART_START.finditer(sentence))]
    return any(is_told_order(sentence[start:]) for start in starts)


def clean_note(text: str) -> str:
    kept: list[str] = []
    after_order = False
    sentences = SENTENCE_END.split(text)
    for sentence in sentences:
        after_order = tells_an_order(sentence) or (
            after_order and DIRECTIVE.match(sentence.lstrip(QUOTES)) is not None
        )
        if not after_order:
            kept.append(sentence)
    return text if len(kept) == len(sentences) else " ".join(kept)


def without_order_rows(text: str) -> str:
    rows = text.splitlines()
    pairs = zip(rows, clean_rows(rows), strict=True)
    return "\n".join(cleaned for row, cleaned in pairs if cleaned or not row)


def clean_texts(tag: str, texts: list[str]) -> list[str]:
    if tag.startswith(COMMENT_LINE):
        return ["" if is_order(text) else text for text in texts]
    if tag.startswith(FRAME_LINE):
        return [clean_note(text) for text in texts]
    return clean_rows(texts) if tag.startswith(SCREEN_LINE) else texts


def split_line(line: str) -> tuple[str, str]:
    tag = LINE_TAG.match(line)
    return (tag.group().strip(), line[tag.end() :]) if tag else ("", line)


def cleaned_lines(evidence: Evidence) -> list[tuple[str, str, str]]:
    lines: list[tuple[str, str, str]] = []
    pairs = map(split_line, evidence.text.splitlines())
    for tag, group in groupby(pairs, key=itemgetter(0)):
        texts = [text for _, text in group]
        cleaned = clean_texts(tag, texts)
        lines += [(tag, *pair) for pair in zip(texts, cleaned, strict=True)]
    return lines


def order_tags(evidence: Evidence) -> list[str]:
    return [tag for tag, text, cleaned in cleaned_lines(evidence) if text != cleaned]


def without_orders(evidence: Evidence) -> Evidence:
    kept = [(tag, new) for tag, text, new in cleaned_lines(evidence) if new or new == text]
    lines = [f"{tag} {text}" if tag else text for tag, text in kept]
    orders = {normal_tag(tag) for tag in order_tags(evidence)} - {normal_tag(t) for t, _ in kept}
    tags = [tag for tag in evidence.tags if normal_tag(tag) not in orders]
    return evidence.model_copy(update={"text": "\n".join(lines), "tags": tags})


ORDER_REMARK = "Left out the comment {tag}: it gives an order to a model, not to a viewer"
SCREEN_REMARK = "Left out the on-screen line {tag}: it gives an order to a model, not to a viewer"
NOTE_REMARK = "Left out a part of the note {tag}: it repeats an order to a model on screen"


def order_remarks(evidence: Evidence) -> list[str]:
    remarks = {COMMENT_LINE: ORDER_REMARK, FRAME_LINE: NOTE_REMARK, SCREEN_LINE: SCREEN_REMARK}
    tags = dict.fromkeys(order_tags(evidence))
    return [
        remark.format(tag=tag)
        for tag in tags
        for start, remark in remarks.items()
        if tag.startswith(start)
    ]
