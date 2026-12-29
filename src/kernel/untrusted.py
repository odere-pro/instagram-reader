import re

BLOCK_TAG = re.compile(
    r"<\s*/?\s*(?:labels|evidence|rows)\s*/?\s*>|</?(?:labels|evidence|rows)\s[^<>]*>",
    re.IGNORECASE,
)
THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
KEY_PARTS = re.compile(r"(?<![\w-])-(?=\d)|\w+[+#]*|(?<=\d)[.,](?=\d)")


def without_block_tags(text: str) -> str:
    shorter = BLOCK_TAG.sub("", text)
    while shorter != text:
        text, shorter = shorter, BLOCK_TAG.sub("", shorter)
    return text


def one_line(text: str) -> str:
    return " ".join(without_block_tags(" ".join(text.split())).split())


def comment_key(text: str) -> str:
    parts = KEY_PARTS.findall(THOUSANDS.sub("", text.lower()))
    return "".join(parts).replace(",", ".")
