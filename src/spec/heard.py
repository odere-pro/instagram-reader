import re
from itertools import pairwise

from kernel.models import Entity, Evidence
from spec.clean import plain
from spec.entities import spellings
from spec.match import holds
from spec.tags import LINE_TAG

SPEECH_LINE = "[ASR "
NAMED = ("person", "organization", "product", "place")
WORD = re.compile(r"[^\W_]+(?:['\u2019.-][^\W_]+)*")
SHORTEST_WORD = 4
SHORTEST_ANCHOR = 3
COMMON_WORDS = frozenset(
    [
        "about", "after", "all", "also", "and", "any", "are", "back", "been", "before", "but",
        "came", "can", "come", "comes", "could", "day", "did", "does", "done", "down", "each",
        "else", "even", "ever", "every", "find", "for", "from", "gave", "get", "gets", "give",
        "gives", "goes", "gone", "good", "got", "had", "has", "have", "her", "here", "him",
        "his", "how", "into", "its", "just", "keep", "kept", "know", "last", "let", "like",
        "long", "look", "made", "make", "makes", "many", "more", "most", "much", "must", "need",
        "never", "new", "next", "not", "now", "off", "once", "one", "only", "our", "out",
        "over", "own", "put", "said", "same", "say", "says", "see", "seen", "sees", "sent",
        "she", "should", "show", "shows", "some", "soon", "still", "such", "take", "takes",
        "tell", "than", "that", "the", "their", "them", "then", "there", "these", "they",
        "this", "those", "time", "told", "too", "took", "two", "under", "until", "use", "used",
        "uses", "very", "want", "was", "way", "well", "went", "were", "what", "when", "where",
        "which", "who", "why", "will", "with", "work", "would", "yes", "yet", "you", "your",
    ]
)
DOT_ABOVE = "\u0307"


def lowered(text: str) -> str:
    return text.lower().replace(DOT_ABOVE, "")


def one_edit(first: str, second: str) -> bool:
    if first == second or abs(len(first) - len(second)) > 1:
        return False
    short, long = sorted((first, second), key=len)
    same = next((n for n, letter in enumerate(short) if letter != long[n]), len(short))
    rest = short[same + 1 :] if len(short) == len(long) else short[same:]
    return rest == long[same + 1 :]


def misheard(name: list[str], heard: list[str]) -> bool:
    if len(name) != len(heard):
        return False
    changed = [(a, b) for a, b in zip(name, heard, strict=True) if a != b]
    anchors = [a for a, b in zip(name, heard, strict=True) if a == b and len(a) >= SHORTEST_ANCHOR]
    if len(changed) != 1 or not anchors:
        return False
    word, other = changed[0]
    plural = f"{word}s" == other or word == f"{other}s"
    lettered = word.isalpha() and other.isalpha()
    if len(word) < SHORTEST_WORD or not lettered or plural or other in COMMON_WORDS:
        return False
    return one_edit(word, other)


def phrases(line: str, size: int) -> list[str]:
    words = list(WORD.finditer(line))
    runs = [words[start : start + size] for start in range(len(words) - size + 1)]
    return [
        line[run[0].start() : run[-1].end()]
        for run in runs
        if all(not line[a.end() : b.start()].strip() for a, b in pairwise(run))
    ]


def heard_as(name: str, speech: list[str]) -> list[str]:
    words = WORD.findall(lowered(name))
    if len(words) < 2:
        return []
    found = [phrase for line in speech for phrase in phrases(line, len(words))]
    return [phrase for phrase in found if misheard(words, WORD.findall(lowered(phrase)))]


def with_heard(entities: list[Entity], evidence: Evidence) -> list[Entity]:
    lines = evidence.text.splitlines()
    speech = [LINE_TAG.sub("", line) for line in lines if line.startswith(SPEECH_LINE)]
    written = "\n".join(line for line in lines if not line.startswith(SPEECH_LINE)).lower()
    known = {plain(spelling) for entity in entities for spelling in spellings(entity)}
    settled: list[Entity] = []
    for entity in entities:
        found: list[str] = []
        if entity.type in NAMED and holds(written, entity.name):
            found = [
                phrase
                for phrase in heard_as(entity.name, speech)
                if plain(phrase) not in known and not holds(written, phrase)
            ]
        settled.append(entity.model_copy(update={"variants": [*entity.variants, *found]}))
    return settled
