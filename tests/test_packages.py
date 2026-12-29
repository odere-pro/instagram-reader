import importlib.util
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("RS-22")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
FEATURES = [
    "cli",
    "config",
    "evidence",
    "fetch",
    "gateway",
    "kernel",
    "media",
    "ocr",
    "pipeline",
    "render",
    "spec",
    "transcribe",
    "vision",
    "visuals",
]


def feature_folders() -> list[str]:
    return sorted(p.name for p in SRC.iterdir() if (p / "__init__.py").is_file())


def wheel_packages() -> list[str]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    listed = data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    return sorted(Path(item).name for item in listed)


def test_there_are_fourteen_feature_folders() -> None:
    assert feature_folders() == FEATURES


@pytest.mark.parametrize("feature", FEATURES)
def test_each_feature_has_its_tests_inside(feature: str) -> None:
    assert any((SRC / feature / "tests").glob("test_*.py"))


def test_wheel_packages_equal_the_feature_folders() -> None:
    assert wheel_packages() == feature_folders()


def test_wheel_leaves_out_tests_and_folder_docs() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    excluded = data["tool"]["hatch"]["build"]["targets"]["wheel"]["exclude"]
    assert excluded == ["**/tests/**", "**/AGENTS.md", "**/TODO.md"]


@pytest.mark.parametrize("feature", FEATURES)
def test_no_feature_name_shadows_an_installed_module(feature: str) -> None:
    spec = importlib.util.find_spec(feature)
    assert spec is not None
    assert spec.submodule_search_locations is not None
    assert [Path(p) for p in spec.submodule_search_locations] == [SRC / feature]


def test_command_starts_from_cli_main() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert data["project"]["scripts"] == {"reel2spec": "cli.main:main"}


def test_no_module_keeps_the_old_package_in_an_import() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for folder in ("src", "evals")
        for path in (ROOT / folder).rglob("*.py")
        if "reel2spec." in path.read_text()
        and any(
            line.lstrip().startswith(("from reel2spec", "import reel2spec"))
            for line in path.read_text().splitlines()
        )
    ]
    assert offenders == []
