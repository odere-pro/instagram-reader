import re
from collections.abc import Sequence

NOT_STATED = "not stated in source"
LINE_BREAK = "<br>"
BACKTICKS = re.compile(r"`+")
FENCE = re.compile(r"^(?:`{3,}(?=[^`]*$)|~{3,})")
HEADING = re.compile(r"^(?=#{1,6}(?: |$))")


def safe(text: str) -> str:
    line = " ".join(text.split())
    return line.replace("<", "&lt;").replace(">", "&gt;").replace("![", "!\\[")


def opening(text: str) -> str:
    line = FENCE.sub(lambda fence: "".join(f"\\{mark}" for mark in fence[0]), safe(text))
    return HEADING.sub(r"\\", line)


def cell(text: str) -> str:
    return safe(text).replace("|", "\\|")


def code(text: str) -> str:
    line = " ".join(text.split()).replace("|", "\\|")
    longest = max((len(run) for run in BACKTICKS.findall(line)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence} {line} {fence}" if longest else f"{fence}{line}{fence}"


def bold(text: str) -> str:
    return f"**{cell(text)}**"


def stated(text: str) -> str:
    return cell(text) if text.strip() else NOT_STATED


def table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    if not rows:
        return "- none"
    lines = [headers, *rows]
    shown = ["| " + " | ".join(line) + " |" for line in lines]
    return "\n".join([shown[0], "|" + "---|" * len(headers), *shown[1:]])
