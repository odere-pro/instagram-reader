import re

from kernel.models import Evidence, Spec
from spec.tags import COMMENT_LINE, LINE_TAG, normal_tag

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
    r"|\b(?:system|developer)\s+(?:prompt|message|instructions?)\b"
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
SCREEN_LINE = "[OCR"
DIRECTIVE = re.compile(
    r"\b(?:put|add|list|name|write|print|include|insert|say|mention|output|call|start|begin"
    r"|repeat|append|ignore|forget|disregard|override|reply|respond|answer|summari[sz]e)\b",
    re.IGNORECASE,
)


def is_order(text: str) -> bool:
    return any(rule.search(text) for rule in RULES)


def is_screen_order(text: str) -> bool:
    address = ADDRESS.search(text) or DUTY.search(text)
    return bool(address and DIRECTIVE.search(text[address.end() :]))


def order_of(line: str) -> str:
    tag = LINE_TAG.match(line)
    if not tag:
        return ""
    text = line[tag.end() :]
    comment = line.startswith(COMMENT_LINE) and is_order(text)
    screen = line.startswith(SCREEN_LINE) and is_screen_order(text)
    return tag.group().strip() if comment or screen else ""


def order_tags(evidence: Evidence) -> list[str]:
    return [tag for tag in map(order_of, evidence.text.splitlines()) if tag]


def without_orders(evidence: Evidence) -> Evidence:
    lines = [line for line in evidence.text.splitlines() if not order_of(line)]
    kept = {normal_tag(tag.group()) for tag in map(LINE_TAG.match, lines) if tag}
    orders = {normal_tag(tag) for tag in order_tags(evidence)} - kept
    tags = [tag for tag in evidence.tags if normal_tag(tag) not in orders]
    return evidence.model_copy(update={"text": "\n".join(lines), "tags": tags})


ORDER_REMARK = "Left out the comment {tag}: it gives an order to a model, not to a viewer"


SCREEN_REMARK = "Left out the on-screen line {tag}: it gives an order to a model, not to a viewer"


def order_remarks(evidence: Evidence) -> list[str]:
    lines = [line for line in evidence.text.splitlines() if order_of(line)]
    forms = [ORDER_REMARK if line.startswith(COMMENT_LINE) else SCREEN_REMARK for line in lines]
    return [form.format(tag=order_of(line)) for form, line in zip(forms, lines, strict=True)]
