import re

from kernel.models import Entity, Evidence, Fact, Spec
from spec.clean import plain
from spec.entities import NAME_VERSION, VERSIONED, spellings
from spec.match import holds
from spec.orders import without_orders
from spec.tags import LINE_TAG, cited_tags, normal_tag, source_tags

LANGUAGE_TAG = "LANG"
PACK_ENDS = ("<evidence>", "</evidence>")
NAME_WORD = re.compile(r"[^\W\d_]{2,}")
ENGLISH = "version release number current latest minimum required model software app tool product"
SWEDISH = "versionsnummer versionen modell programvara appen verktyg senaste"
UKRAINIAN = "версія номер версії модель моделі остання мінімальна поточна програма застосунок"
NO_NAME = frozenset(f"{ENGLISH} {SWEDISH} {UKRAINIAN} name the of".split())
SHORT_START = 5


def proof_text(spec: Spec, evidence: Evidence) -> str:
    cited = {tag for source_tag in source_tags(spec) for tag in cited_tags(source_tag)}
    wanted = {*cited, LANGUAGE_TAG}
    lines = []
    for line in without_orders(evidence).text.splitlines():
        tag = LINE_TAG.match(line)
        if line in PACK_ENDS or (tag and normal_tag(tag.group()) in wanted):
            lines.append(line)
    return "\n".join(lines)


def main_text(spec: Spec) -> str:
    texts = [spec.one_line_summary, spec.problem, spec.solution]
    texts += [claim.claim for claim in spec.claims]
    texts += [insight.point for insight in spec.insights]
    return "\n".join(texts)


def is_main(name: str, main: str) -> bool:
    bare = NAME_VERSION.sub("", name.strip())
    return holds(main, bare) or any(
        len(word) >= SHORT_START and plain(bare).startswith(plain(word))
        for word in NAME_WORD.findall(main)
    )


def main_entities(entities: list[Entity], main: str) -> list[Entity]:
    return [e for e in entities if any(is_main(name, main) for name in spellings(e))]


def is_main_version(fact: Fact, entities: list[Entity], main: str) -> bool:
    named = [
        e
        for e in entities
        if e.type in VERSIONED
        and any(holds(fact.name, NAME_VERSION.sub("", name)) for name in spellings(e))
    ]
    if named:
        return bool(main_entities(named, main))
    words = [word for word in NAME_WORD.findall(fact.name) if plain(word) not in NO_NAME]
    return not words or any(is_main(word, main) for word in words)


def main_versions(
    facts: list[Fact], entities: list[Entity], main: str
) -> tuple[list[Fact], list[str]]:
    kept = [f for f in facts if f.kind != "version" or is_main_version(f, entities, main)]
    return kept, [
        f"Dropped the version {fact.name!r} = {fact.value!r}: it is not part of the main idea"
        for fact in facts
        if fact not in kept
    ]
