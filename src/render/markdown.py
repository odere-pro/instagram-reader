import re
from collections.abc import Mapping, Sequence

from kernel.models import NextAction, ReelInfo, Spec, Visual
from render.figures import figures, flow_diagram, has_diagram
from render.insights import insight_section
from render.tables import NOT_STATED, bold, cell, code, opening, safe, stated, table

CODE_KINDS = ("command", "code", "setting")
PROOF_LABELS = {
    "numbers": "numbers",
    "demo": "demo",
    "screen_recording": "screen recording",
    "source_cited": "cited source",
    "spoken_only": "spoken claim only",
    "none": "none",
}
AI_LABEL = "**An AI model wrote this spec.** Check each item against its source tag."
NOT_DEFINED = "not defined in source"
GUESS = "a guess: the Reel has no speech"


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {opening(line)}" for line in lines) or "- none"


def _or_not_stated(text: str) -> str:
    return safe(text) if text.strip() else NOT_STATED


def _author(info: ReelInfo) -> str:
    handle = info.author_handle.lstrip("@")
    if info.author_name and handle:
        return f"{info.author_name} (@{handle})"
    return info.author_name or (f"@{handle}" if handle else "")


def _summary(spec: Spec) -> str:
    note = f". {spec.proof_note}" if spec.proof_note.strip() else ""
    fields = [
        ("Caveat", spec.caveat),
        ("Problem", spec.problem),
        ("Solution", spec.solution),
        ("Type", spec.content_type),
        ("Proof shown", f"{PROOF_LABELS[spec.proof]}{note}"),
    ]
    lines = [f"**{name}:** {safe(text)}" for name, text in fields if text.strip()]
    return "\n\n".join([opening(spec.one_line_summary), *lines])


def _steps(spec: Spec) -> str:
    steps = [
        f"{number}. {opening(step.action)} {safe(step.source_tag)}"
        for number, step in enumerate(spec.steps, 1)
    ]
    return "\n\n".join(
        [
            "**Prerequisites**",
            _bullets(spec.prerequisites or [NOT_STATED]),
            "**Steps**",
            "\n".join(steps) or _bullets([NOT_STATED]),
            f"**Expected result:** {_or_not_stated(spec.expected_result)}",
        ]
    )


def _flow(spec: Spec, visuals: Sequence[Visual]) -> str:
    if not spec.flow and not spec.links:
        return "- none"
    stages = [
        [str(number), bold(stage.name), stated(stage.role), cell(stage.source_tag)]
        for number, stage in enumerate(spec.flow, 1)
    ]
    links = [
        [cell(link.start), cell(link.end), stated(link.label), cell(link.source_tag)]
        for link in spec.links
    ]
    blocks = [
        table(["#", "Stage", "Role", "Source"], stages) if stages else "",
        table(["From", "To", "Label", "Source"], links) if links else "",
        "" if has_diagram(visuals) else flow_diagram([s.name for s in spec.flow], spec.links),
    ]
    return "\n\n".join(block for block in blocks if block)


def _examples(spec: Spec) -> str:
    rows = [
        [cell(e.input), stated(e.decision), stated(e.result), cell(e.source_tag)]
        for e in spec.examples
    ]
    return table(["Input", "Decision", "Result", "Source"], rows)


def _unit(value: str, unit: str) -> str:
    mark = re.escape(unit.strip())
    held = re.search(rf"^{mark}(?![^\W\d_])|(?<![^\W\d_]){mark}$", value.strip(), re.IGNORECASE)
    return "" if held or not mark else f" {cell(unit)}"


def _facts(spec: Spec) -> str:
    rows = []
    for fact in spec.facts:
        value = code(fact.value) if fact.kind in CODE_KINDS else cell(fact.value)
        shown = f"{value}{_unit(fact.value, fact.unit)}"
        rows.append([cell(fact.name), shown, fact.kind, cell(fact.source_tag)])
    return table(["Fact", "Value", "Kind", "Source"], rows)


def _terms(spec: Spec) -> str:
    rows = [
        [
            bold(term.term),
            stated(term.definition) if term.status == "defined" else NOT_DEFINED,
            cell(term.source_tag),
        ]
        for term in spec.terms
    ]
    return table(["Term", "Definition", "Source"], rows)


def _entities(spec: Spec) -> str:
    rows = [
        [bold(e.name), e.type, cell(", ".join(e.variants)), e.confidence, cell(e.source_tag)]
        for e in spec.entities
    ]
    return table(["Name", "Type", "Also written", "Confidence", "Source"], rows)


def _claims(spec: Spec) -> str:
    rows = [
        [
            cell(c.claim),
            stated(c.metric),
            stated(c.baseline),
            stated(c.pass_threshold),
            stated(c.how_to_verify),
            cell(c.source_tag),
        ]
        for c in spec.claims
    ]
    headers = ["Claim", "Metric", "Baseline", "Pass threshold", "How to verify", "Source"]
    return table(headers, rows)


def _comments(spec: Spec) -> str:
    rows = [[note.kind, cell(note.text), cell(note.source_tag)] for note in spec.comment_notes]
    return table(["Kind", "Comment", "Source"], rows)


def _data(spec: Spec) -> str:
    items = sorted(spec.data_to_collect, key=lambda item: item.priority)
    rows = [[i.priority, cell(i.what), cell(i.why), cell(i.where_to_get)] for i in items]
    return table(["Priority", "What", "Why", "Where to get it"], rows)


def _action(number: int, action: NextAction) -> str:
    line = f"{number}. **{action.kind.replace('_', ' ')}:** {safe(action.action)}"
    test = action.pass_test.strip()
    return f"{line}\n   - Pass test: {safe(test)}" if test else line


def _actions(spec: Spec) -> str:
    lines = [_action(number, action) for number, action in enumerate(spec.next_actions, 1)]
    return "\n".join(lines) or "- none"


def _testable(spec: Spec) -> str:
    return "**Yes.**" if spec.testable_now else f"**No.** Blocker: {_or_not_stated(spec.blocker)}"


def _language(spec: Spec, stats: Mapping[str, object]) -> str:
    if not spec.language.strip():
        return NOT_STATED
    return f"{spec.language} ({GUESS})" if stats.get("segments") == 0 else spec.language


def _source(spec: Spec, info: ReelInfo, stats: Mapping[str, object]) -> str:
    fields = {
        "URL": info.url,
        "Author": _author(info),
        "Uploaded": info.upload_date,
        "Duration": f"{info.duration_s:.1f} s",
        "Language": _language(spec, stats),
        **stats,
    }
    return table(["Field", "Value"], [[name, cell(str(value))] for name, value in fields.items()])


def render_markdown(
    spec: Spec,
    info: ReelInfo,
    stats: Mapping[str, object],
    findings: list[str],
    visuals: Sequence[Visual] = (),
) -> str:
    bodies = [
        ("Summary", _summary(spec)),
        ("Infographics", figures(visuals)),
        ("Insights", insight_section(spec.insights)),
        ("Steps", _steps(spec)),
        ("Flow", _flow(spec, visuals)),
        ("Examples", _examples(spec)),
        ("Facts", _facts(spec)),
        ("Terms", _terms(spec)),
        ("Entities", _entities(spec)),
        ("Claims", _claims(spec)),
        ("Comments", _comments(spec)),
        ("Research questions", _bullets(spec.research_questions)),
        ("Data to collect", _data(spec)),
        ("Next actions", _actions(spec)),
        ("Testable now", _testable(spec)),
        ("Ambiguities", _bullets(spec.ambiguities)),
        ("Source", _source(spec, info, stats)),
        ("Checks", _bullets(findings)),
    ]
    sections = [
        f"## {number}. {title}\n\n{body}\n" for number, (title, body) in enumerate(bodies, 1)
    ]
    return "\n".join([f"# Reel spec: {info.id}\n", f"{AI_LABEL}\n", *sections])
