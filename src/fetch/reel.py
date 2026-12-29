import re

CODE = r"[A-Za-z0-9_-]{5,64}"
ID = re.compile(CODE)
LINK = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?instagram\.com/"
    r"(?!share/)(?:[A-Za-z0-9._]+/)?(?:reel|reels|p|tv)/"
    rf"({CODE})/?(?:[?#].*)?",
    re.IGNORECASE,
)
FORMS = (
    "Give an ID such as CxAmPlE_1-2 "
    "or a link such as https://www.instagram.com/reel/CxAmPlE_1-2/"
)
SHARE_HINT = (
    "A share link holds no Reel ID. Open it in a browser and copy the link of the Reel"
)


class BadReel(ValueError):
    def __init__(self, cause: str, fix: str) -> None:
        super().__init__(f"{cause}. {fix}")
        self.cause = cause
        self.fix = fix


def reel_id(value: str) -> str:
    text = value.strip()
    if ID.fullmatch(text):
        return text
    match = LINK.fullmatch(text)
    if match:
        return match.group(1)
    hint = SHARE_HINT if "/share/" in text.lower() else FORMS
    raise BadReel(f"Not a Reel ID or URL: {text!r}", hint)


def reel_url(value: str) -> str:
    return f"https://www.instagram.com/reel/{reel_id(value)}/"
