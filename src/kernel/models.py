from typing import Literal

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = "6"

EntityType = Literal[
    "person", "organization", "product", "place", "link", "concept", "protocol", "category"
]
Confidence = Literal["high", "med", "low"]
Priority = Literal["P1", "P2", "P3"]
InsightKind = Literal[
    "mapping",
    "steps",
    "comparison",
    "recommendation",
    "warning",
    "definition",
    "analogy",
    "other",
]
FactKind = Literal["number", "version", "command", "setting", "price", "link", "code"]
ContentType = Literal[
    "tutorial",
    "explainer",
    "product_promo",
    "travel",
    "opinion",
    "news",
    "recipe",
    "ad",
    "other",
]
TermStatus = Literal["defined", "not_defined"]
ProofKind = Literal["numbers", "demo", "screen_recording", "source_cited", "spoken_only", "none"]
CommentKind = Literal["correction", "confirmation", "question", "link", "other"]
ActionKind = Literal["feasibility_check", "build", "measure", "research"]
VisualKind = Literal["tier_list", "table", "diagram", "chart", "picture", "none"]
Shape = Literal["box", "oval", "diamond"]
Direction = Literal["down", "right"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReelInfo(_Strict):
    id: str
    url: str
    caption: str
    hashtags: list[str]
    author_name: str
    author_handle: str
    upload_date: str
    duration_s: float
    comments: list[str]


class Segment(_Strict):
    start_s: float
    end_s: float
    text: str


class Transcript(_Strict):
    language: str
    segments: list[Segment]


class OcrLine(_Strict):
    frame: int
    text: str
    score: float


class Evidence(_Strict):
    text: str
    tags: list[str]
    promotion_dropped: int = 0


class Entity(_Strict):
    type: EntityType
    name: str
    variants: list[str]
    confidence: Confidence
    source_tag: str


class Claim(_Strict):
    claim: str
    metric: str
    baseline: str
    pass_threshold: str
    how_to_verify: str
    source_tag: str


class Term(_Strict):
    status: TermStatus
    term: str
    definition: str
    source_tag: str


class Step(_Strict):
    action: str
    source_tag: str


class Insight(_Strict):
    kind: InsightKind
    point: str
    details: list[str]
    source_tag: str


class FlowStep(_Strict):
    name: str
    role: str
    source_tag: str


class Link(_Strict):
    start: str
    end: str
    label: str
    source_tag: str


class Example(_Strict):
    input: str
    decision: str
    result: str
    source_tag: str


class CommentNote(_Strict):
    kind: CommentKind
    text: str
    source_tag: str


class NextAction(_Strict):
    kind: ActionKind
    action: str
    pass_test: str


class Fact(_Strict):
    kind: FactKind
    name: str
    value: str
    unit: str
    source_tag: str


class DataItem(_Strict):
    priority: Priority
    what: str
    why: str
    where_to_get: str


class Spec(_Strict):
    one_line_summary: str
    caveat: str
    problem: str
    solution: str
    language: str
    content_type: ContentType
    ad_disclosed: bool | None
    proof: ProofKind
    proof_note: str
    terms: list[Term]
    insights: list[Insight]
    prerequisites: list[str]
    steps: list[Step]
    expected_result: str
    flow: list[FlowStep]
    links: list[Link]
    examples: list[Example]
    facts: list[Fact]
    entities: list[Entity]
    claims: list[Claim]
    comment_notes: list[CommentNote]
    research_questions: list[str]
    data_to_collect: list[DataItem]
    ambiguities: list[str]
    next_actions: list[NextAction]
    testable_now: bool
    blocker: str


class TierItem(_Strict):
    tier: str
    item: str
    reason: str


class Box(_Strict):
    name: str
    number: str = ""
    detail: str = ""
    items: list[str] = []
    shape: Shape = "box"
    group: str = ""


class Arrow(_Strict):
    start: str
    end: str
    label: str = ""


class Drawing(_Strict):
    kind: VisualKind
    title: str
    direction: Direction = "down"
    tiers: list[TierItem] = []
    columns: list[str] = []
    rows: list[list[str]] = []
    boxes: list[Box] = []
    arrows: list[Arrow] = []


class Visual(_Strict):
    frame: int
    image: str
    drawing: Drawing | None


class Meta(_Strict):
    id: str
    url: str
    author_name: str
    author_handle: str
    upload_date: str
    duration_s: float
    prompt_version: str
    visual_prompt_version: str
    frame_prompt_version: str = ""
    written_by: Literal["ai"] = "ai"
    models: list[str]
    degraded: bool
    segments: int
    frames: int
    ocr_lines: int
    ocr_unique_lines: int
    ocr_frames: int
    ocr_frames_cited: int
    comments: int
    comments_cited: int
    subtitle_lines_dropped: int
    promotion_lines_dropped: int


class SpecFile(_Strict):
    schema_version: str
    meta: Meta
    spec: Spec
    visuals: list[Visual]
    findings: list[str]
