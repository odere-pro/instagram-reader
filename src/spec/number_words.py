import re
from functools import lru_cache

from kernel.models import Evidence
from spec.tags import LINE_TAG

SPEECH_LINE = "[ASR "
LANGUAGE_LINE = "[LANG] "
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
APOSTROPHES = str.maketrans({"\u2019": "'", "\u02bc": "'"})
LETTER = r"[^\W\d_]"
JOINTS = ("and", "och")
DIGITS_BEFORE = re.compile(r"\d[\s-]*$")
HALVES = {"half", "hälften", "половина"}
HALF = "50 %"
HUNDRED = 100


def by_word(rows: dict[str, str]) -> dict[str, str]:
    return {word: number for number, words in rows.items() for word in words.split()}


def with_joined(words: dict[str, str]) -> dict[str, str]:
    tens = {word: int(n) for word, n in words.items() if int(n) in range(20, 100, 10)}
    units = {word: int(n) for word, n in words.items() if int(n) < 10}
    joined = {
        ten + unit: str(tens[ten] + units[unit])
        for ten in tens.keys() - HALVES
        for unit in units
    }
    return {**joined, **words}


NUMBER_WORDS: dict[str, dict[str, str]] = {
    "en": by_word(
        {
            "1": "one",
            "2": "two twice",
            "3": "three",
            "4": "four",
            "5": "five",
            "6": "six",
            "7": "seven",
            "8": "eight",
            "9": "nine",
            "10": "ten",
            "11": "eleven",
            "12": "twelve",
            "13": "thirteen",
            "14": "fourteen",
            "15": "fifteen",
            "16": "sixteen",
            "17": "seventeen",
            "18": "eighteen",
            "19": "nineteen",
            "20": "twenty",
            "30": "thirty",
            "40": "forty",
            "50": "fifty half",
            "60": "sixty",
            "70": "seventy",
            "80": "eighty",
            "90": "ninety",
            "100": "hundred",
        }
    ),
    "sv": with_joined(
        by_word(
            {
                "1": "ett",
                "2": "två",
                "3": "tre",
                "4": "fyra",
                "5": "fem",
                "6": "sex",
                "7": "sju",
                "8": "åtta",
                "9": "nio",
                "10": "tio",
                "11": "elva",
                "12": "tolv",
                "13": "tretton",
                "14": "fjorton",
                "15": "femton",
                "16": "sexton",
                "17": "sjutton",
                "18": "arton",
                "19": "nitton",
                "20": "tjugo",
                "30": "trettio",
                "40": "fyrtio",
                "50": "femtio hälften",
                "60": "sextio",
                "70": "sjuttio",
                "80": "åttio",
                "90": "nittio",
                "100": "hundra",
            }
        )
    ),
    "uk": by_word(
        {
            "1": "один одна",
            "2": "два дві",
            "3": "три",
            "4": "чотири",
            "5": "п'ять",
            "6": "шість",
            "7": "сім",
            "8": "вісім",
            "9": "дев'ять",
            "10": "десять",
            "11": "одинадцять",
            "12": "дванадцять",
            "13": "тринадцять",
            "14": "чотирнадцять",
            "15": "п'ятнадцять",
            "16": "шістнадцять",
            "17": "сімнадцять",
            "18": "вісімнадцять",
            "19": "дев'ятнадцять",
            "20": "двадцять",
            "30": "тридцять",
            "40": "сорок",
            "50": "п'ятдесят половина",
            "60": "шістдесят",
            "70": "сімдесят",
            "80": "вісімдесят",
            "90": "дев'яносто",
            "100": "сто",
            "200": "двісті",
            "300": "триста",
            "400": "чотириста",
            "500": "п'ятсот",
            "600": "шістсот",
            "700": "сімсот",
            "800": "вісімсот",
            "900": "дев'ятсот",
        }
    ),
}
SCALES: dict[str, dict[str, str]] = {
    "en": by_word({"100": "hundred", "1000": "thousand", "1000000": "million"}),
    "sv": by_word({"100": "hundra", "1000": "tusen", "1000000": "miljon miljoner"}),
    "uk": by_word({"1000": "тисяча тисячі тисяч", "1000000": "мільйон мільйони мільйонів"}),
}

Count = tuple[int, int]


def scaled(count: Count, scale: int) -> Count | None:
    total, current = count
    if scale > HUNDRED:
        return total + max(current, 1) * scale, 0
    return (total, max(current, 1) * scale) if current < HUNDRED else None


def added(count: Count, value: int) -> Count | None:
    total, current = count
    room = 10 ** len(str(value))
    fits = current % room == 0 and current % HUNDRED != 10
    return (total, current + value) if fits else None


def grown(count: Count, word: str, language: str) -> Count | None:
    scale = SCALES[language].get(word)
    return scaled(count, int(scale)) if scale else added(count, int(NUMBER_WORDS[language][word]))


def alone(pattern: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!{LETTER})(?<!{LETTER}')(?:{pattern})(?!'?{LETTER})")


@lru_cache
def run_pattern(language: str) -> re.Pattern[str]:
    words = (NUMBER_WORDS[language].keys() | SCALES[language].keys()) - HALVES
    word = f"(?:{'|'.join(sorted(words, key=len, reverse=True))})"
    return alone(rf"{word}(?:[\s-]+(?:(?:{'|'.join(JOINTS)})\s+)?{word})*")


def run_in_digits(found: re.Match[str], language: str) -> str:
    words = WORD.findall(found.group())
    if words[0] in SCALES[language] and DIGITS_BEFORE.search(found.string[: found.start()]):
        return found.group()
    parts: list[str] = []
    count: Count = (0, 0)
    last = ""
    for word in words:
        if word in JOINTS:
            if last not in SCALES[language]:
                parts += [str(sum(count)), word]
                count = (0, 0)
            continue
        more = grown(count, word, language)
        if more is None:
            parts.append(str(sum(count)))
            more = grown((0, 0), word, language)
        count = more or (0, 0)
        last = word
    return " ".join([*parts, str(sum(count))])


HALF_WORD = re.compile(rf"(?<!and a )(?<!och en ){alone('|'.join(HALVES)).pattern}")


def in_digits(line: str, language: str) -> str:
    if language not in NUMBER_WORDS:
        return line
    plain = line.translate(APOSTROPHES)
    halved = HALF_WORD.sub(HALF, plain)
    return run_pattern(language).sub(lambda found: run_in_digits(found, language), halved)


def speech_in_digits(evidence: Evidence) -> str:
    lines = evidence.text.splitlines()
    language = next((x[len(LANGUAGE_LINE) :] for x in lines if x.startswith(LANGUAGE_LINE)), "")
    speech = [LINE_TAG.sub("", x).lower() for x in lines if x.startswith(SPEECH_LINE)]
    read = [in_digits(line, language.strip().lower()) for line in speech]
    return "\n".join(new for new, line in zip(read, speech, strict=True) if new != line)
