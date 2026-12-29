import re

BLOCK_TAG = re.compile(r"<\s*/?\s*(?:labels|evidence|rows)\s*>", re.IGNORECASE)


def without_block_tags(text: str) -> str:
    shorter = BLOCK_TAG.sub("", text)
    while shorter != text:
        text, shorter = shorter, BLOCK_TAG.sub("", shorter)
    return text


def one_line(text: str) -> str:
    return " ".join(without_block_tags(" ".join(text.split())).split())
