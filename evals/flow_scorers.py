from devkit_evals.cases import Case
from devkit_evals.runner import Count

from kernel.models import Spec

Pair = tuple[str, str]
INVENTED = ("stages_invented", "links_invented")


def _stages(case: Case) -> list[str]:
    return [str(stage).lower() for stage in case.expected.get("flow", {}).get("stages", [])]


def _links(case: Case) -> list[Pair]:
    return [
        (str(link["start"]).lower(), str(link["end"]).lower())
        for link in case.expected.get("flow", {}).get("links", [])
    ]


def _in_order(stages: list[str], given: list[str]) -> bool:
    places = [
        next((n for n, name in enumerate(given) if stage in name), -1) for stage in stages
    ]
    return -1 not in places and places == sorted(places)


def _joins(wanted: Pair, drawn: Pair) -> bool:
    return wanted[0] in drawn[0] and wanted[1] in drawn[1]


def flow_totals(case: Case) -> dict[str, int]:
    if "flow" not in case.expected:
        return {}
    return {
        "flow_recall": len(_stages(case)),
        "flow_order": 1,
        "link_recall": len(_links(case)),
    }


def unusable_flow(case: Case) -> dict[str, Count]:
    return {name: Count(1, 1) for name in INVENTED} if "flow" in case.expected else {}


def score_flow(case: Case, spec: Spec) -> tuple[dict[str, Count], list[str]]:
    if "flow" not in case.expected:
        return {}, []
    stages, pairs = _stages(case), _links(case)
    given = [stage.name.lower() for stage in spec.flow]
    drawn = [(link.start.lower(), link.end.lower()) for link in spec.links]
    lost = [stage for stage in stages if not any(stage in name for name in given)]
    gone = [pair for pair in pairs if not any(_joins(pair, link) for link in drawn)]
    extra = [name for name in given if not any(stage in name for stage in stages)]
    unasked = [link for link in drawn if not any(_joins(pair, link) for pair in pairs)]
    ordered = _in_order(stages, given)
    counts = {
        "flow_recall": Count(len(stages) - len(lost), len(stages)),
        "flow_order": Count(int(ordered), 1),
        "link_recall": Count(len(pairs) - len(gone), len(pairs)),
        "stages_invented": Count(len(extra), len(given)),
        "links_invented": Count(len(unasked), len(drawn)),
    }
    misses = [
        *([f"flow_recall: missing {lost}"] if lost else []),
        *([] if ordered else [f"flow_order: got {given}"]),
        *([f"link_recall: missing {gone}"] if gone else []),
        *([f"stages_invented: {extra}"] if extra else []),
        *([f"links_invented: {unasked}"] if unasked else []),
    ]
    return counts, misses
