import re
from unicodedata import category, normalize

from kernel.models import DataItem, Insight, Spec

TAG_NAME = (
    r"(?:CAPTION|HASHTAGS|AUTHOR|LANG|ASR(?:\s+\d+:\d+)?|(?:OCR|FRAME)(?:\s+f?\d+)?"
    r"|COMMENT(?:\s+\d+)?)"
)
EVIDENCE_TAG = re.compile(
    rf"\[\s*{TAG_NAME}(?:\s*[,;-]\s*(?:{TAG_NAME}|f?\d+(?::\d+)?))*\s*\]"
)
JSON_MARKS = re.compile(r"""['"]?\s*\}\s*,?\s*\{?\s*$""")

FIELD_END = re.compile(r"[\s,;]*\bsource_tag\s*:[\s\[\]\"'.]*$")
SEPARATORS = re.compile(r"(?<!\S)([/|])(?:\s+[/|])+(?!\S)")
EDGES = re.compile(r"^(?:[/|]\s+)+|(?:\s+[/|])+$|^[/|]$")


PLACEHOLDERS = frozenset({"", "none", "n/a", "na", "null", "unknown", "-"})
NOT_STATED_FORMS = frozenset(
    {
        "notstated",
        "notstatedinsource",
        "notstatedinthesource",
        "notdefined",
        "notdefinedinsource",
        "notdefinedinthesource",
    }
)
SIGN = r"(?:\+{2,}|(?<=\w)[+#](?!\w))"
VOWEL_SIGNS = "".join(chr(n) for n in range(0x0900, 0x1100) if category(chr(n)).startswith("M"))
WORDS = re.compile(rf"[\w{VOWEL_SIGNS}]+{SIGN}?")
UNSPACED = re.compile(
    "[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u309f\u3400-\u4dbf\u4e00-\u9fff]"
)
UNSPACED_END = ("?", "\uff1f", "\u3002")
UNSPACED_SENTENCE = 4


def one_form(text: str) -> str:
    letters = [normalize("NFKC", c) if c.isalpha() or c.isdecimal() else c for c in text]
    return normalize("NFC", "".join(letters))


def plain(text: str) -> str:
    return "".join(WORDS.findall(one_form(text).lower()))


def is_placeholder(text: str) -> bool:
    bare = text.strip().strip(".").strip().lower()
    return bare in PLACEHOLDERS or plain(bare) in NOT_STATED_FORMS


def stated(text: str) -> str:
    return "" if is_placeholder(text) else text


def without_tags(insight: Insight) -> Insight:
    details = [EVIDENCE_TAG.sub("", detail).strip() for detail in insight.details]
    return insight.model_copy(update={"details": [d for d in details if d]})


def without_json_marks(text: str) -> str:
    found = JSON_MARKS.search(text)
    if found is None:
        return text
    before = text[: found.start()]
    return text if before.count("{") > before.count("}") else before


def tidy(text: str) -> str:
    bare = FIELD_END.sub("", without_json_marks(EVIDENCE_TAG.sub("", text)))
    return EDGES.sub("", SEPARATORS.sub(r"\1", " ".join(bare.split()))).strip()


def tidy_fields(item, *names: str):
    return item.model_copy(update={name: tidy(getattr(item, name)) for name in names})


def blank_unstated(item, *names: str):
    return item.model_copy(update={name: stated(getattr(item, name)) for name in names})


def is_sentence(text: str) -> bool:
    unspaced = len(UNSPACED.findall(text))
    ended = unspaced > 0 and text.endswith(UNSPACED_END)
    return len(text.split()) > 1 or unspaced >= UNSPACED_SENTENCE or ended


def sentences(texts: list[str]) -> list[str]:
    tidied = [tidy(text) for text in texts]
    return [text for text in tidied if is_sentence(text) and not is_placeholder(text)]


def unique_data(items: list[DataItem]) -> list[DataItem]:
    unique: list[DataItem] = []
    for item in items:
        if plain(item.what) not in {plain(u.what) for u in unique}:
            unique.append(item)
    return unique


def kept(items: list, name: str) -> list:
    return [item for item in items if not is_placeholder(getattr(item, name))]


def drop_placeholders(spec: Spec) -> Spec:
    texts = ("caveat", "problem", "solution", "proof_note", "expected_result", "blocker")
    spec = blank_unstated(tidy_fields(spec, "one_line_summary", *texts), *texts)
    flow = [blank_unstated(tidy_fields(s, "name", "role"), "role") for s in spec.flow]
    links = [tidy_fields(link, "start", "end", "label") for link in spec.links]
    examples = [
        blank_unstated(tidy_fields(e, "input", "decision", "result"), "decision", "result")
        for e in spec.examples
    ]
    measures = ("metric", "baseline", "pass_threshold")
    claims = [
        blank_unstated(tidy_fields(c, *measures), *measures, "how_to_verify") for c in spec.claims
    ]
    terms = [blank_unstated(tidy_fields(t, "term", "definition"), "definition") for t in spec.terms]
    actions = [
        blank_unstated(tidy_fields(a, "action", "pass_test"), "pass_test")
        for a in spec.next_actions
    ]
    facts = [blank_unstated(fact, "unit") for fact in spec.facts]
    data = [blank_unstated(item, "why", "where_to_get") for item in spec.data_to_collect]
    entities = [
        e.model_copy(update={"variants": [v for v in e.variants if not is_placeholder(v)]})
        for e in spec.entities
    ]
    return spec.model_copy(
        update={
            "terms": kept(terms, "term"),
            "insights": [without_tags(i) for i in kept(spec.insights, "point")],
            "prerequisites": [
                text for text in map(tidy, spec.prerequisites) if not is_placeholder(text)
            ],
            "steps": kept([tidy_fields(s, "action") for s in spec.steps], "action"),
            "flow": kept(flow, "name"),
            "links": kept(kept(links, "start"), "end"),
            "examples": kept(examples, "input"),
            "facts": kept(facts, "value"),
            "entities": kept(entities, "name"),
            "claims": kept(claims, "claim"),
            "comment_notes": kept([tidy_fields(n, "text") for n in spec.comment_notes], "text"),
            "research_questions": sentences(spec.research_questions),
            "data_to_collect": unique_data(kept(data, "what")),
            "ambiguities": sentences(spec.ambiguities),
            "next_actions": kept(actions, "action"),
        }
    )
