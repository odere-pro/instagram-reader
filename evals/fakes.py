import json

from devkit_evals.cases import Case

EVIDENCE = "<evidence>\n[CAPTION] Meet the Zento Lamp by Lumora\n</evidence>"
TAGS = ["[CAPTION]"]


def case(tags=("product_promo",), **expected):
    base = {
        "entities": [{"type": "product", "name": "Zento Lamp"}],
        "content_type": "product_promo",
    }
    return Case(
        id="c1",
        tags=tuple(tags),
        split="dev",
        expected={**base, **expected},
        input={"evidence": EVIDENCE, "tags": TAGS},
    )


def spec_json(
    entities=None,
    claims=None,
    content_type="product_promo",
    insights=None,
    summary="s",
    facts=None,
    solution="Solution.",
    flow=None,
    links=None,
    examples=None,
    next_actions=None,
):
    claim_fields = {"metric": "", "baseline": "", "pass_threshold": ""}
    return json.dumps(
        {
            "one_line_summary": summary,
            "caveat": "",
            "problem": "Problem.",
            "solution": solution,
            "proof": "none",
            "proof_note": "",
            "terms": [],
            "prerequisites": [],
            "steps": [],
            "expected_result": "",
            "comment_notes": [],
            "testable_now": False,
            "blocker": "",
            "flow": flow or [],
            "links": links or [],
            "examples": examples or [],
            "facts": facts or [],
            "insights": insights or [],
            "language": "en",
            "content_type": content_type,
            "ad_disclosed": None,
            "entities": [
                {"variants": [], **entity}
                for entity in (
                    entities
                    if entities is not None
                    else [
                        {
                            "type": "product",
                            "name": "Zento Lamp",
                            "source_tag": "[CAPTION]",
                            "confidence": "high",
                        }
                    ]
                )
            ],
            "claims": [{**claim_fields, **claim} for claim in claims or []],
            "research_questions": ["What is it?"],
            "data_to_collect": [
                {"what": "price", "why": "compare", "where_to_get": "store", "priority": "P1"}
            ],
            "ambiguities": [],
            "next_actions": next_actions or [],
        }
    )


def hits(result, name):
    return (result.counts[name].hits, result.counts[name].total)
