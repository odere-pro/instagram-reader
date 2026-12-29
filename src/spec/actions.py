from kernel.models import FlowStep, NextAction, Spec, Term
from spec.clean import plain


def has_steps(spec: Spec) -> bool:
    return bool(spec.steps) or any(i.kind == "steps" and i.details for i in spec.insights)


TECHNIQUE_TYPES = ("tutorial", "explainer")
NO_PROOF = ("spoken_only", "none")
ACTION_ORDER = ("feasibility_check", "build", "measure", "research")
FEASIBILITY_ACTION = "Confirm that the technique of the source exists and that a tool supports it"
FEASIBILITY_TERMS = ". Start with the terms that the source does not define: "
FEASIBILITY_CRITERION = "A primary source describes the technique and names a tool that supports it"
BUILD_ACTION = "Build a small prototype of the flow of the source and run each example"
BUILD_CRITERION = "The prototype gives each result of the source: "


def undefined_terms(spec: Spec) -> list[str]:
    return [term.term for term in spec.terms if not term.definition.strip()]


def with_stage_roles(terms: list[Term], stages: list[FlowStep]) -> list[Term]:
    roles = {plain(stage.name): stage for stage in stages if stage.role.strip()}
    return [
        term.model_copy(
            update={"status": "defined", "definition": stage.role, "source_tag": stage.source_tag}
        )
        if not term.definition.strip() and (stage := roles.get(plain(term.term)))
        else term
        for term in terms
    ]


def with_build(spec: Spec) -> list[NextAction]:
    actions = list(spec.next_actions)
    results = [f"{e.input!r} gives {e.result!r}" for e in spec.examples if e.result.strip()]
    builds = [n for n, action in enumerate(actions) if action.kind == "build"]
    if not spec.flow or not results or any(actions[n].pass_test.strip() for n in builds):
        return actions
    pass_test = BUILD_CRITERION + "; ".join(results)
    if builds:
        actions[builds[0]] = actions[builds[0]].model_copy(update={"pass_test": pass_test})
        return actions
    return [*actions, NextAction(kind="build", action=BUILD_ACTION, pass_test=pass_test)]


def order_actions(spec: Spec) -> list[NextAction]:
    actions = with_build(spec)
    unproven = spec.content_type in TECHNIQUE_TYPES and bool(spec.claims) and spec.proof in NO_PROOF
    if unproven and not any(action.kind == "feasibility_check" for action in actions):
        undefined = undefined_terms(spec)
        terms = FEASIBILITY_TERMS + ", ".join(undefined) if undefined else ""
        actions.append(
            NextAction(
                kind="feasibility_check",
                action=FEASIBILITY_ACTION + terms,
                pass_test=FEASIBILITY_CRITERION,
            )
        )
    return sorted(actions, key=lambda action: ACTION_ORDER.index(action.kind))


def open_points(spec: Spec) -> list[str]:
    points = [f"The source does not define the term {term!r}" for term in undefined_terms(spec)]
    points += [
        f"The source does not describe the stage {stage.name!r}"
        for stage in spec.flow
        if not stage.role.strip()
    ]
    if spec.content_type in TECHNIQUE_TYPES and not has_steps(spec):
        points.append("The source gives no steps")
    for entity in spec.entities:
        if entity.variants:
            names = " and ".join(repr(name) for name in [entity.name, *entity.variants])
            points.append(f"The evidence spells one name in more than one way: {names}")
    for claim in spec.claims:
        missing = [
            label
            for label, value in (
                ("baseline", claim.baseline),
                ("pass threshold", claim.pass_threshold),
            )
            if not value.strip()
        ]
        if claim.metric.strip() and missing:
            points.append(
                f"The source gives no {' and no '.join(missing)} for the claim {claim.claim!r}"
            )
    return points


def without_repeats(texts: list[str]) -> list[str]:
    unique: list[str] = []
    for text in texts:
        if plain(text) not in {plain(u) for u in unique}:
            unique.append(text)
    return unique


NOTHING_TO_TEST = "the source gives no testable claim and no example"
NO_PROCEDURE = "the source gives no steps, and no flow with an example"


def test_blocker(spec: Spec) -> str:
    if not spec.claims and not spec.examples:
        return NOTHING_TO_TEST
    if not has_steps(spec) and not (spec.flow and spec.examples):
        return NO_PROCEDURE
    return ""


def settle_testable(spec: Spec) -> tuple[Spec, list[str]]:
    reason = test_blocker(spec)
    if spec.testable_now and not reason:
        return spec.model_copy(update={"blocker": ""}), []
    if spec.testable_now:
        changed = spec.model_copy(update={"testable_now": False, "blocker": reason})
        return changed, [f"Changed testable_now to no: {reason}"]
    return spec.model_copy(update={"blocker": spec.blocker.strip() or reason}), []
