import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from kernel.models import SpecFile, Visual

IMAGE_NAME = "frame_{number:03d}.jpg"
OLD_IMAGES = "frame_*.jpg"
STAGE = ".reel2spec-"


def image_names(visuals: list[Visual], reel: str) -> list[Visual]:
    return [
        visual.model_copy(update={"image": f"{reel}/{IMAGE_NAME.format(number=visual.frame)}"})
        for visual in visuals
    ]


def write_files(
    spec_file: SpecFile, markdown: str, evidence: str, specs_dir: Path, frames: list[Path]
) -> Path:
    reel = spec_file.meta.id
    texts = {
        "schema.json": json.dumps(SpecFile.model_json_schema(), indent=2),
        f"{reel}.json": spec_file.model_dump_json(indent=2),
        f"{reel}.evidence.txt": evidence,
        f"{reel}.md": markdown,
    }
    images = {visual.image: frames[visual.frame - 1] for visual in spec_file.visuals}
    specs_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=STAGE, dir=specs_dir) as made:
        stage = Path(made)
        for name, text in texts.items():
            (stage / name).write_text(text, encoding="utf-8")
        for name, frame in images.items():
            (stage / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(frame, stage / name)
        for name in (*images, *texts):
            (specs_dir / name).parent.mkdir(exist_ok=True)
            (stage / name).replace(specs_dir / name)
    for old in (specs_dir / reel).glob(OLD_IMAGES):
        if f"{reel}/{old.name}" not in images:
            old.unlink()
    return specs_dir / f"{reel}.md"
