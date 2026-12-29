import ast
import importlib
import inspect
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("RS-25")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PORT_FEATURES = ["kernel", "gateway", "fetch", "media"]
MODEL_KEYS = ("openrouter_model", "ollama_model", "whisper_model")


def code_files(skip: tuple[str, ...] = ()) -> list[Path]:
    return sorted(
        path
        for path in SRC.rglob("*.py")
        if "tests" not in path.relative_to(SRC).parts
        and path.relative_to(SRC).parts[0] not in skip
    )


def imported_roots(path: Path) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def port_classes(feature: str) -> list[type]:
    module = importlib.import_module(f"{feature}.ports")
    return [
        member
        for _, member in inspect.getmembers(module, inspect.isclass)
        if member.__module__ == module.__name__ and getattr(member, "_is_protocol", False)
    ]


def fake_ports() -> list[tuple[type, object]]:
    from fetch.fakes import FakeDownloader
    from fetch.ports import Downloader
    from gateway.fakes import FakeProvider
    from gateway.ports import Provider
    from kernel.fakes import FixedClock
    from kernel.ports import Clock
    from media.fakes import FakeRunner
    from media.ports import Runner

    return [
        (Clock, FixedClock(datetime(2026, 1, 2, tzinfo=UTC))),
        (Runner, FakeRunner([])),
        (Provider, FakeProvider([])),
        (Downloader, FakeDownloader({})),
    ]


@pytest.mark.parametrize("feature", PORT_FEATURES)
def test_each_port_file_holds_narrow_protocols(feature: str) -> None:
    assert (SRC / feature / "ports.py").is_file()
    assert (SRC / feature / "fakes.py").is_file()
    ports = port_classes(feature)
    assert ports
    for port in ports:
        methods = [
            name
            for name, member in vars(port).items()
            if inspect.isfunction(member) and not name.startswith("_")
        ]
        assert 1 <= len(methods) <= 2, port.__name__


@pytest.mark.parametrize("port,fake", fake_ports(), ids=lambda item: type(item).__name__)
def test_each_fake_satisfies_its_port(port: type, fake: object) -> None:
    assert isinstance(fake, port)


def test_only_gateway_imports_httpx_or_ollama() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in code_files(skip=("gateway",))
        if imported_roots(path) & {"httpx", "ollama"}
    ]
    assert offenders == []


def test_only_config_and_cli_read_the_environment() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in code_files(skip=("config", "cli"))
        if "os.environ" in path.read_text() or "getenv" in path.read_text()
    ]
    assert offenders == []


def test_no_model_id_is_in_src() -> None:
    values = tomllib.loads((ROOT / "reel2spec.toml").read_text())
    ids = [values[key] for key in MODEL_KEYS]
    offenders = [
        str(path.relative_to(ROOT))
        for path in code_files()
        if any(model in path.read_text() for model in ids)
    ]
    assert offenders == []


def test_the_file_holds_the_three_model_ids() -> None:
    values = tomllib.loads((ROOT / "reel2spec.toml").read_text())
    for key in MODEL_KEYS:
        assert isinstance(values[key], str) and values[key]
