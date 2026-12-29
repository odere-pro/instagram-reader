import re
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FRAME_SIZE = (640, 360)
FONT_SIZE = 36
WRAP_WIDTH = 28
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "DejaVuSans.ttf",
)
LISTED_VOICE = re.compile(r"^(?P<name>\S.*?)\s+(?P<lang>[a-z]{2,3})_\w+\s+#", re.MULTILINE)
NOVELTY_VOICES = frozenset(
    {
        "Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Good News",
        "Jester", "Organ", "Superstar", "Trinoids", "Whisper", "Wobble", "Zarvox",
    }
)


@dataclass(frozen=True)
class ClipCase:
    id: str
    lang: str
    voice: str | None
    speech: str
    screen_text: str


def pick_voice(case: ClipCase, run=subprocess.run) -> str | None:
    listing = run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    names = [
        found["name"] for found in LISTED_VOICE.finditer(listing) if found["lang"] == case.lang
    ]

    def rank(name: str) -> tuple[bool, bool, str]:
        return not is_voice(name, case.voice), name in NOVELTY_VOICES, name

    return min(names, key=rank, default=None)


def is_voice(listed: str, voice: str | None) -> bool:
    return listed.split(" (")[0] == voice


def _font() -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, FONT_SIZE)
        except OSError:
            continue
    return ImageFont.load_default(size=FONT_SIZE)


def _draw_frame(text: str, target: Path) -> None:
    image = Image.new("RGB", FRAME_SIZE, "white")
    draw = ImageDraw.Draw(image)
    draw.multiline_text(
        (30, 40), "\n".join(textwrap.wrap(text, WRAP_WIDTH)), fill="black", font=_font()
    )
    image.save(target)


def make_clip(case: ClipCase, out_dir: Path, run=subprocess.run) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    frame = out_dir / f"{case.id}.png"
    clip = out_dir / f"{case.id}.mp4"
    _draw_frame(case.screen_text, frame)
    if case.voice is None:
        audio_input = ["-f", "lavfi", "-t", "4", "-i", "sine=frequency=440:duration=4"]
    else:
        speech = out_dir / f"{case.id}.aiff"
        run(["say", "-v", case.voice, "-o", str(speech), case.speech], check=True)
        audio_input = ["-i", str(speech)]
    run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-framerate", "5", "-i", str(frame),
            *audio_input,
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(clip),
        ],
        check=True,
    )
    return clip
