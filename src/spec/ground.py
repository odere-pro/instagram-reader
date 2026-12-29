import re

from kernel.models import (
    CommentNote,
    Entity,
    Evidence,
    FlowStep,
    Insight,
    Link,
    Spec,
    Term,
)
from spec.actions import has_steps, open_points, order_actions, settle_testable, without_repeats
from spec.amounts import amount_findings
from spec.clean import drop_placeholders, plain
from spec.entities import (
    merge_entities,
    settle_spelling,
    version_facts,
    with_concepts,
    without_handles,
)
from spec.facts import ground_facts, ground_thresholds, grounds, with_spoken
from spec.heard import with_heard
from spec.kinds import settle_proof, settle_type
from spec.match import holds
from spec.offers import without_offers
from spec.orders import order_remarks, order_tags, without_orders
from spec.proof import main_entities, main_text, main_versions
from spec.repair import settle_tags
from spec.tags import (
    COMMENT_TAG,
    cited_items,
    cited_tags,
    comment_items,
    evidence_lines,
    normal_tag,
    source_tags,
    tags_known,
    without_comments,
)

ROW_WORD = re.compile(r"[^\W_]+(?:(?:\.|(?<=\d),(?=\d))[^\W_]+)*")
PART_BREAK = re.compile(r"\s+(?:is|are)\s+|\s*(?:->|[:=→();]|(?<!\d),|,(?!\d))\s*|\s+-\s+")
LINK_WORDS = frozenset({"is", "are", "the", "a", "an", "in", "of", "as", "and", "to", "for", "at"})
WHOLE = "whole"
WORDS_ONLY = "words"

FIELD_ITEM = re.compile(r"^\s*source_tag\s*:")


def holds_word(text: str, word: str) -> bool:
    return holds(text, word, whole=True)


def support(everything: str, detail: str) -> str:
    if holds(everything, detail):
        return WHOLE
    parts = [part for part in PART_BREAK.split(detail) if plain(part)]
    if len(parts) > 1 and all(holds(everything, part) for part in parts):
        return WHOLE
    words = [word for word in ROW_WORD.findall(detail.lower()) if word not in LINK_WORDS]
    if words and all(holds_word(everything, word) for word in words):
        return WORDS_ONLY
    return ""


def ground_mapping(insight: Insight, everything: str) -> tuple[list[str], list[str]]:
    details: list[str] = []
    weak: list[str] = []
    remarks: list[str] = []
    for detail in dict.fromkeys(insight.details):
        found = support(everything, detail)
        if not found:
            remarks.append(
                f"Dropped {detail!r} from insight {insight.point!r}: "
                "the evidence does not hold it"
            )
            continue
        if found == WORDS_ONLY:
            weak.append(repr(detail))
        details.append(detail)
    if weak:
        remarks.append(
            f"Check {len(weak)} of {len(details)} items of the insight {insight.point!r}: "
            f"the evidence holds each word of an item, not the whole text: {'; '.join(weak)}"
        )
    return details, remarks


def ground_insights(insights: list[Insight], everything: str) -> tuple[list[Insight], list[str]]:
    kept: list[Insight] = []
    remarks: list[str] = []
    for insight in insights:
        details = [d for d in dict.fromkeys(insight.details) if not FIELD_ITEM.match(d)]
        insight = insight.model_copy(update={"details": details})
        if insight.kind == "mapping":
            details, notes = ground_mapping(insight, everything)
            remarks.extend(notes)
        kept.append(insight.model_copy(update={"details": details}))
    return kept, remarks


def ground_flow(
    flow: list[FlowStep], links: list[Link], everything: str
) -> tuple[list[FlowStep], list[Link], list[str]]:
    remarks: list[str] = []
    stages: list[FlowStep] = []
    for stage in flow:
        if holds(everything, stage.name):
            stages.append(stage)
        else:
            remarks.append(f"Dropped flow stage {stage.name!r}: the evidence does not name it")
    kept: list[Link] = []
    for link in links:
        if holds(everything, link.start) and holds(everything, link.end):
            kept.append(link)
        else:
            remarks.append(
                f"Dropped link {link.start!r} to {link.end!r}: the evidence does not name each end"
            )
    return stages, kept, remarks


def ground_terms(terms: list[Term], everything: str) -> tuple[list[Term], list[str]]:
    kept_terms: list[Term] = []
    remarks: list[str] = []
    for term in terms:
        if holds(everything, term.term):
            kept_terms.append(term)
        else:
            remarks.append(f"Dropped term {term.term!r}: the evidence does not hold it")
    return kept_terms, remarks


def ground_comments(
    notes: list[CommentNote], orders: frozenset[str] = frozenset()
) -> tuple[list[CommentNote], list[str]]:
    kept_notes: list[CommentNote] = []
    remarks: list[str] = []
    for note in notes:
        cited = cited_tags(note.source_tag)
        if orders & set(cited):
            continue
        if all(tag.startswith(COMMENT_TAG) for tag in cited):
            kept_notes.append(note)
        else:
            remarks.append(f"Dropped comment note {note.text!r}: it cites no comment")
    return kept_notes, remarks


def evidence_form(source_tag: str, forms: dict[str, str]) -> str:
    cited = cited_tags(source_tag)
    if not all(tag in forms for tag in cited):
        return source_tag
    return " ".join(forms[tag] for tag in cited)


def trusted(evidence: Evidence) -> Evidence:
    return without_comments(without_orders(evidence))


def ground_spec(spec: Spec, evidence: Evidence) -> tuple[Spec, list[str]]:
    own = trusted(evidence)
    spec, offer_remarks = without_offers(drop_placeholders(spec), own.text)
    spec, tag_remarks = settle_tags(spec, own)
    measured, notes = grounds(own)
    spoken = with_spoken(measured, own)
    facts, fact_remarks = ground_facts(spec.facts, spoken, notes)
    everything = f"{measured}\n{notes}"
    figures = f"{spoken}\n{notes}"
    insights, insight_remarks = ground_insights(spec.insights, figures)
    flow, links, flow_remarks = ground_flow(spec.flow, spec.links, everything)
    terms, term_remarks = ground_terms(spec.terms, everything)
    orders = frozenset(normal_tag(tag) for tag in order_tags(evidence))
    comment_notes, comment_remarks = ground_comments(spec.comment_notes, orders)
    comment_remarks += order_remarks(evidence)
    claims, claim_remarks = ground_thresholds(spec.claims, figures)
    lines = evidence_lines(own)
    entities = with_concepts(
        [
            settle_spelling(entity, lines)
            for entity in with_heard(
                merge_entities(without_handles(spec.entities, lines)), own
            )
        ],
        terms,
        everything,
    )
    main = main_text(spec)
    facts, version_remarks = main_versions(facts, entities, main)
    facts = version_facts(main_entities(entities, main), facts, lines)
    order = {normal_tag(tag): index for index, tag in enumerate(evidence.tags)}

    def position(item) -> int:
        return min(order.get(tag, len(order)) for tag in cited_tags(item.source_tag))

    forms = {normal_tag(tag): tag for tag in evidence.tags}

    def formed(items: list) -> list:
        return [
            item.model_copy(update={"source_tag": evidence_form(item.source_tag, forms)})
            for item in items
        ]

    def tagged(items: list) -> list:
        return formed(sorted(items, key=position))

    grounded = spec.model_copy(
        update={
            "terms": formed(terms),
            "steps": formed(spec.steps),
            "flow": formed(flow),
            "links": formed(links),
            "examples": formed(spec.examples),
            "insights": tagged(insights),
            "facts": tagged(facts),
            "entities": tagged(entities),
            "claims": tagged(claims),
            "comment_notes": tagged(comment_notes),
        }
    )
    grounded, type_remarks = settle_type(grounded, lines)
    grounded, proof_remarks = settle_proof(grounded, lines)
    type_remarks += proof_remarks
    if grounded.content_type == "tutorial" and not has_steps(grounded):
        grounded = grounded.model_copy(update={"content_type": "explainer"})
        type_remarks.append(
            "Changed the type from tutorial to explainer: the source gives no steps"
        )
    grounded = grounded.model_copy(
        update={
            "next_actions": order_actions(grounded),
            "ambiguities": without_repeats([*grounded.ambiguities, *open_points(grounded)]),
        }
    )
    grounded, test_remarks = settle_testable(grounded)
    remarks = [
        *offer_remarks,
        *tag_remarks,
        *flow_remarks,
        *insight_remarks,
        *fact_remarks,
        *version_remarks,
        *term_remarks,
        *claim_remarks,
        *comment_remarks,
        *type_remarks,
        *test_remarks,
    ]
    return grounded, remarks


OCR_TAG = "OCR"


def source_use(spec: Spec, evidence: Evidence) -> dict[str, int]:
    known = {normal_tag(tag) for tag in evidence.tags}
    cited = {tag for source_tag in source_tags(spec) for tag in cited_tags(source_tag)}
    frames = {tag for tag in known if tag.startswith(OCR_TAG)}
    comments = {tag for tag in known if tag.startswith(COMMENT_TAG)}
    return {
        "ocr_frames": len(frames),
        "ocr_frames_cited": len(frames & cited),
        "comments": len(comments),
        "comments_cited": len(comments & cited),
    }


SEVERAL = re.compile(r"\band\b|[,;]")
NO_BUILD_STEP = "No build step with a pass test: the source gives a flow and an example"


def entity_findings(entities: list[Entity], evidence: Evidence) -> list[str]:
    everything = "\n".join(grounds(evidence))
    findings: list[str] = []
    for entity in entities:
        found = support(everything, entity.name)
        if found == WORDS_ONLY:
            findings.append(
                f"Entity {entity.name!r} is not in the evidence text as written: "
                "the evidence holds each word of it"
            )
        elif not found:
            findings.append(f"Entity {entity.name!r} is not in the evidence text")
    return findings


def tag_findings(items: list[tuple[str, str]], evidence: Evidence) -> list[str]:
    known = {normal_tag(tag) for tag in evidence.tags}
    return [
        f"{label} cites unknown tag {source_tag}"
        for label, source_tag in items
        if not tags_known(source_tag, known)
    ]


def check_spec(spec: Spec, evidence: Evidence) -> list[str]:
    own = trusted(evidence)
    findings = [
        *tag_findings(cited_items(spec.model_copy(update={"comment_notes": []})), own),
        *tag_findings(comment_items(spec), evidence),
    ]
    findings.extend(entity_findings(spec.entities, own))
    measured, notes = grounds(own)
    findings.extend(amount_findings(spec, f"{with_spoken(measured, own)}\n{notes}"))
    if spec.entities or spec.claims:
        if not spec.insights:
            findings.append("No insight")
        if not spec.research_questions:
            findings.append("No research question")
        if not spec.data_to_collect:
            findings.append("No data to collect")
    for claim in spec.claims:
        if SEVERAL.search(claim.metric):
            findings.append(
                f"Claim {claim.claim!r} names more than one metric: split the claim"
            )
    built = any(a.kind == "build" and a.pass_test.strip() for a in spec.next_actions)
    if spec.flow and spec.examples and not built:
        findings.append(NO_BUILD_STEP)
    return findings
