import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from gateway.ports import Provider
from gateway.shape import CutAnswer
from kernel.models import CommentNote, Entity, Evidence, Spec
from spec.clean import drop_placeholders, is_placeholder, kept, tidy_fields
from spec.definitions import settled_terms
from spec.names import entity_of, left_out
from spec.orders import without_orders
from spec.prompt import SUMMARY_FIELD, build_prompt, comment_prompt, name_prompt
from spec.tags import without_comments

ATTEMPTS = 5
GAP_ATTEMPTS = 2
COMMENT_ATTEMPTS = 2
NAME_LIMIT = 3
GAP_LISTS = ("research_questions", "data_to_collect")
LOG = logging.getLogger("reel2spec.spec")


def with_note_again(prompt: str, times: int) -> str:
    note = prompt.rsplit("\n\n", 1)[-1]
    return "\n\n".join([prompt, *[note] * times])


def later_answer(provider: Provider, prompt: str, schema: dict) -> str | None:
    try:
        return provider.complete(prompt, schema).text
    except CutAnswer:
        return ""
    except Exception as error:  # noqa: BLE001
        kind = type(error).__name__
        LOG.warning("a later model call failed, the answer so far stays: %s", kind)
        return None


def gaps_of(spec: Spec) -> tuple[str, ...]:
    if not (spec.entities or spec.claims):
        return ()
    summary = () if not is_placeholder(spec.one_line_summary) else (SUMMARY_FIELD,)
    return (*summary, *(name for name in GAP_LISTS if not getattr(spec, name)))


def fill_gaps(spec: Spec, evidence: Evidence, provider: Provider, schema: dict) -> Spec:
    for attempt in range(GAP_ATTEMPTS):
        gaps = gaps_of(spec)
        if not gaps:
            break
        prompt = with_note_again(build_prompt(evidence, False, gaps), attempt)
        answer = later_answer(provider, prompt, schema)
        if answer is None:
            break
        try:
            second = drop_placeholders(Spec.model_validate_json(answer))
        except ValidationError:
            continue
        spec = spec.model_copy(update={name: getattr(second, name) for name in gaps})
    return spec


def try_prompt(evidence: Evidence, attempt: int) -> str:
    if attempt == 0:
        return build_prompt(evidence, False)
    return with_note_again(build_prompt(evidence, True), attempt - 1)


def first_answer(evidence: Evidence, provider: Provider, schema: dict) -> Spec:
    for attempt in range(ATTEMPTS - 1):
        try:
            answer = provider.complete(try_prompt(evidence, attempt), schema)
            return drop_placeholders(Spec.model_validate_json(answer.text))
        except (CutAnswer, ValidationError):
            continue
    answer = provider.complete(try_prompt(evidence, ATTEMPTS - 1), schema)
    return drop_placeholders(Spec.model_validate_json(answer.text))


class CommentAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment_notes: list[CommentNote]


def comment_notes(evidence: Evidence, provider: Provider) -> list[CommentNote]:
    schema = CommentAnswer.model_json_schema()
    for attempt in range(COMMENT_ATTEMPTS):
        answer = later_answer(provider, comment_prompt(evidence, attempt > 0), schema)
        if answer is None:
            break
        try:
            notes = CommentAnswer.model_validate_json(answer).comment_notes
        except ValidationError:
            continue
        return kept([tidy_fields(note, "text") for note in notes], "text")
    return []


class NameKind(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["person", "organization", "product", "place", "none"]


def caption_entities(spec: Spec, evidence: Evidence, provider: Provider) -> list[Entity]:
    schema = NameKind.model_json_schema()
    found: list[Entity] = []
    for name in left_out(spec.entities, evidence)[:NAME_LIMIT]:
        answer = later_answer(provider, name_prompt(evidence, name), schema)
        if answer is None:
            break
        try:
            kind = NameKind.model_validate_json(answer).kind
        except ValidationError:
            continue
        if kind != "none":
            found.append(entity_of(name, kind))
    return found


def extract_spec(evidence: Evidence, provider: Provider) -> Spec:
    schema = Spec.model_json_schema()
    asked = without_orders(evidence)
    own = without_comments(asked)
    spec = fill_gaps(first_answer(own, provider, schema), own, provider, schema)
    spec = spec.model_copy(
        update={
            "entities": [*spec.entities, *caption_entities(spec, own, provider)],
            "terms": settled_terms(spec.terms, own, provider),
        }
    )
    notes = comment_notes(asked, provider) if asked != own else []
    return spec.model_copy(update={"comment_notes": notes})
