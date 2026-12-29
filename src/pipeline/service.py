from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from config.settings import Settings
from evidence.pack import build_evidence, card_test, pack_lines, without_end_cards
from fetch.download import fetch_reel
from gateway.llm import Recorded, build_provider
from kernel.ending import in_end_part
from kernel.models import (
    SCHEMA_VERSION,
    Insight,
    Meta,
    OcrLine,
    ReelInfo,
    SpecFile,
    Transcript,
)
from media.ffmpeg import extract_audio, extract_frames, probe_duration
from ocr.read import read_frames, without_subtitles
from ocr.scenes import infographic_frames
from pipeline.files import image_names, write_files
from render.markdown import render_markdown
from spec.clean import plain
from spec.extract import extract_spec
from spec.ground import check_spec, ground_spec, source_use
from spec.orders import without_order_rows, without_orders
from spec.prompt import PROMPT_VERSION
from spec.proof import proof_text
from transcribe.whisper import transcribe
from vision.frames import FRAME_PROMPT_VERSION, choose_frames, describe_frames
from visuals.check import without_rankings
from visuals.draw import draw_visuals
from visuals.gains import explained_gains
from visuals.marks import settled_marks
from visuals.prompt import VISUAL_PROMPT_VERSION
from visuals.ranks import rank_findings

FALLBACK_NOTE = "The fallback model answered"
NO_REASON = "OpenRouter gave no answer"
SILENT = Transcript(language="", segments=[])


class Reporter(Protocol):
    def start(self, title: str) -> None: ...

    def finish(self, detail: str) -> None: ...


@dataclass(frozen=True)
class Steps:
    fetch_reel: Callable = fetch_reel
    extract_audio: Callable = extract_audio
    extract_frames: Callable = extract_frames
    transcribe: Callable = transcribe
    read_frames: Callable = read_frames
    describe_frames: Callable = describe_frames
    build_evidence: Callable = build_evidence
    infographic_frames: Callable = infographic_frames
    draw_visuals: Callable = draw_visuals
    extract_spec: Callable = extract_spec
    ground_spec: Callable = ground_spec
    check_spec: Callable = check_spec
    render_markdown: Callable = render_markdown
    build_provider: Callable = build_provider
    probe_duration: Callable = probe_duration


def fallback_text(provider: Recorded) -> str:
    return "; ".join(provider.fallback_reasons) or NO_REASON


def card_frames(
    frames: list[Path],
    shown: list[OcrLine],
    info: ReelInfo,
    transcript: Transcript,
    read: Callable,
) -> set[int]:
    count = len(frames)
    early = [line for line in shown if not in_end_part(line.frame, count)]
    late = [
        line.model_copy(update={"frame": number})
        for number, frame in enumerate(frames, start=1)
        if in_end_part(number, count)
        for line in read([frame])
    ]
    return without_end_cards([*early, *late], count, info.caption, transcript)[1]


def about_kept(
    findings: list[str], before: list[Insight], after: list[Insight]
) -> list[str]:
    gone = {insight.point for insight in before} - {insight.point for insight in after}
    names = [f"insight {point!r}".lower() for point in gone]
    return [text for text in findings if not any(name in text.lower() for name in names)]


def run(
    url: str,
    settings: Settings,
    run_dir: Path,
    provider: Recorded,
    progress: Reporter,
    include_comments: bool = True,
    steps: Steps | None = None,
) -> Path:
    steps = steps or Steps()
    progress.start("Fetch the Reel")
    info, video = steps.fetch_reel(url, settings, run_dir)
    if not info.duration_s:
        info = info.model_copy(update={"duration_s": steps.probe_duration(video)})
    progress.finish(f"{info.id}, {round(info.duration_s)} s of video")
    progress.start("Extract the audio and the frames")
    audio = steps.extract_audio(video, run_dir)
    frames = steps.extract_frames(video, run_dir, settings.max_frames)
    progress.finish(f"{len(frames)} frames")
    progress.start("Transcribe the speech")
    transcript = SILENT if audio is None else steps.transcribe(audio, settings)
    heard = f"language {transcript.language}" if transcript.language else "no speech"
    spoken = f"{len(transcript.segments)} segments, {heard}"
    progress.finish("no sound track" if audio is None else spoken)
    progress.start("Read the on-screen text")
    shown = steps.read_frames(frames, is_card=card_test(info.caption, transcript))
    is_card = card_test(info.caption, transcript, shown)
    ocr_lines, subtitles = without_subtitles(shown, transcript)
    ocr_lines, end_cards, card_lines = without_end_cards(
        ocr_lines, len(frames), info.caption, transcript
    )
    if end_cards:
        end_cards |= card_frames(frames, shown, info, transcript, steps.read_frames)
    in_pack = pack_lines(ocr_lines, info.caption, transcript)
    progress.finish(f"{len(in_pack)} lines, {subtitles} subtitle lines dropped")
    progress.start("Describe the frames")
    numbers = choose_frames(len(frames), ocr_lines, skip=end_cards)
    notes = steps.describe_frames([frames[number - 1] for number in numbers], provider)
    progress.finish(f"{len(notes)} notes")
    progress.start("Redraw the infographics")
    evidence = steps.build_evidence(
        info,
        transcript,
        ocr_lines,
        notes,
        include_comments=include_comments,
        frame_numbers=numbers,
    )
    scenes = {
        number: without_order_rows(text)
        for number, text in steps.infographic_frames(frames, is_card=is_card).items()
    }
    visuals, notes_of_drawings = steps.draw_visuals(
        frames, scenes, without_orders(evidence), provider
    )
    progress.finish(f"{len(visuals)} infographics")
    progress.start("Write the spec")
    spec = steps.extract_spec(evidence, provider)
    spec, dropped = steps.ground_spec(spec, evidence)
    drawings = [visual.drawing for visual in visuals if visual.drawing is not None]
    checks = steps.check_spec(spec, evidence)
    grounded = spec.insights
    insights, copies = without_rankings(grounded, drawings)
    claims, marks = settled_marks(spec.claims, drawings)
    claims, gains = explained_gains(claims, drawings)
    gains += rank_findings([spec.one_line_summary, *(c.claim for c in claims)], drawings)
    spec = spec.model_copy(update={"insights": insights, "claims": claims})
    dropped = about_kept(dropped, grounded, insights)
    checks = about_kept(checks, grounded, insights)
    findings = [*dropped, *copies, *marks, *gains, *checks, *notes_of_drawings]
    if provider.degraded:
        findings.append(f"{FALLBACK_NOTE}: {fallback_text(provider)}")
    meta = Meta(
        id=info.id,
        url=info.url,
        author_name=info.author_name,
        author_handle=info.author_handle,
        upload_date=info.upload_date,
        duration_s=info.duration_s,
        prompt_version=PROMPT_VERSION,
        visual_prompt_version=VISUAL_PROMPT_VERSION,
        frame_prompt_version=FRAME_PROMPT_VERSION,
        models=provider.models,
        degraded=provider.degraded,
        segments=len(transcript.segments),
        frames=len(frames),
        ocr_lines=len(in_pack),
        ocr_unique_lines=len({plain(line.text) for line in in_pack}),
        written_by="ai",
        **source_use(spec, evidence),
        subtitle_lines_dropped=subtitles,
        promotion_lines_dropped=evidence.promotion_dropped + card_lines,
    )
    stats = {
        "prompt_version": meta.prompt_version,
        "visual_prompt_version": meta.visual_prompt_version,
        "frame_prompt_version": meta.frame_prompt_version,
        "schema_version": SCHEMA_VERSION,
        "models": ", ".join(meta.models),
        "segments": meta.segments,
        "frames": meta.frames,
        "ocr_lines": meta.ocr_lines,
        "ocr_unique_lines": meta.ocr_unique_lines,
        "ocr_frames": meta.ocr_frames,
        "ocr_frames_cited": meta.ocr_frames_cited,
        "comments": meta.comments,
        "comments_cited": meta.comments_cited,
        "subtitle_lines_dropped": meta.subtitle_lines_dropped,
        "promotion_lines_dropped": meta.promotion_lines_dropped,
    }
    visuals = image_names(visuals, info.id)
    markdown = steps.render_markdown(spec, info, stats, findings, visuals)
    spec_file = SpecFile(
        schema_version=SCHEMA_VERSION, meta=meta, spec=spec, visuals=visuals, findings=findings
    )
    target = write_files(
        spec_file, markdown, proof_text(spec, evidence), settings.specs_dir, frames
    )
    progress.finish(
        f"{len(spec.insights)} insights, {len(spec.flow)} flow stages, "
        f"{len(spec.facts)} facts, {len(spec.entities)} entities, "
        f"{len(spec.claims)} claims, {len(findings)} findings"
    )
    return target
