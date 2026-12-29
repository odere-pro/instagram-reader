import os
from pathlib import Path

import pytest

from kernel.models import Drawing, Meta, SpecFile, TierItem, Visual
from pipeline.files import image_names, write_files
from spec.fakes import make_spec

pytestmark = pytest.mark.req("RS-12")

TIERS = Drawing(
    kind="tier_list",
    title="Models",
    tiers=[TierItem(tier="S", item="A", reason=""), TierItem(tier="B", item="B", reason="")],
)
OLD = {
    "schema.json": "old schema",
    "abc.json": "old json",
    "abc.evidence.txt": "old evidence",
    "abc.md": "old markdown",
    "abc/frame_002.jpg": "old picture",
    "abc/frame_009.jpg": "older picture",
}


@pytest.fixture
def specs(tmp_path) -> Path:
    folder = tmp_path / "specs"
    (folder / "abc").mkdir(parents=True)
    for name, text in OLD.items():
        (folder / name).write_text(text)
    return folder


@pytest.fixture
def frames(tmp_path) -> list[Path]:
    paths = [tmp_path / f"f{number}.jpg" for number in (1, 2)]
    for path in paths:
        path.write_bytes(b"new picture")
    return paths


def made() -> SpecFile:
    counts = (
        "segments frames ocr_lines ocr_unique_lines ocr_frames ocr_frames_cited comments"
        " comments_cited subtitle_lines_dropped promotion_lines_dropped"
    )
    names = "url author_name author_handle upload_date prompt_version visual_prompt_version"
    fields = {
        **dict.fromkeys(names.split(), "x"),
        **dict.fromkeys(counts.split(), 1),
        "id": "abc",
        "duration_s": 1.0,
        "models": ["m1"],
        "degraded": False,
    }
    meta = Meta.model_validate(fields)
    visuals = image_names([Visual(frame=2, image="", drawing=TIERS)], "abc")
    return SpecFile(
        schema_version="x", meta=meta, spec=make_spec(), visuals=visuals, findings=[]
    )


def held(folder: Path) -> dict[str, str]:
    return {
        str(path.relative_to(folder)): path.read_text(encoding="utf-8")
        for path in folder.rglob("*")
        if path.is_file()
    }


def test_a_good_run_replaces_each_file_and_deletes_the_old_pictures(specs, frames) -> None:
    target = write_files(made(), "# Мій огляд", "<evidence>", specs, frames)
    files = held(specs)
    assert target == specs / "abc.md"
    assert set(files) == {*OLD} - {"abc/frame_009.jpg"}
    assert files["abc.md"] == "# Мій огляд"
    assert files["abc/frame_002.jpg"] == "new picture"
    assert not set(files.values()) & set(OLD.values())


def test_a_text_that_cannot_be_written_keeps_the_earlier_spec(specs, frames) -> None:
    with pytest.raises(UnicodeEncodeError):
        write_files(made(), "# bad \ud800", "<evidence>", specs, frames)
    assert held(specs) == OLD


def test_a_picture_that_cannot_be_copied_keeps_the_earlier_spec(specs, frames) -> None:
    frames[1].unlink()
    with pytest.raises(FileNotFoundError):
        write_files(made(), "# new", "<evidence>", specs, frames)
    assert held(specs) == OLD


def test_a_full_disk_keeps_the_earlier_spec(specs, frames, monkeypatch) -> None:
    write = Path.write_text

    def full(path, text, *args, **kwargs):
        if path.name == "abc.md":
            write(path, text[:2], *args, **kwargs)
            raise OSError(28, os.strerror(28))
        return write(path, text, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", full)
    with pytest.raises(OSError, match="space"):
        write_files(made(), "# new", "<evidence>", specs, frames)
    assert held(specs) == OLD
