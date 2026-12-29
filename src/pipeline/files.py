import json
import shutil
from pathlib import Path

from kernel.models import SpecFile, Visual

IMAGE_NAME = "frame_{number:03d}.jpg"
OLD_IMAGES = "frame_*.jpg"


def save_images(
    visuals: list[Visual], frames: list[Path], specs_dir: Path, reel: str
) -> list[Visual]:
    folder = specs_dir / reel
    for old in folder.glob(OLD_IMAGES):
        old.unlink()
    saved: list[Visual] = []
    for visual in visuals:
        folder.mkdir(parents=True, exist_ok=True)
        name = IMAGE_NAME.format(number=visual.frame)
        shutil.copyfile(frames[visual.frame - 1], folder / name)
        saved.append(visual.model_copy(update={"image": f"{reel}/{name}"}))
    return saved


def write_files(spec_file: SpecFile, markdown: str, evidence: str, specs_dir: Path) -> Path:
    reel = spec_file.meta.id
    specs_dir.mkdir(parents=True, exist_ok=True)
    (specs_dir / "schema.json").write_text(json.dumps(SpecFile.model_json_schema(), indent=2))
    (specs_dir / f"{reel}.json").write_text(spec_file.model_dump_json(indent=2))
    (specs_dir / f"{reel}.evidence.txt").write_text(evidence)
    target = specs_dir / f"{reel}.md"
    target.write_text(markdown)
    return target
