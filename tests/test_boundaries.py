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
MODEL_CLIENTS = {
    "anthropic",
    "google.genai",
    "groq",
    "httpx",
    "litellm",
    "mistralai",
    "ollama",
    "openai",
}
ENVIRONMENT = {"environ", "environb", "getenv", "getenvb"}
LOADERS = {"import_module", "__import__"}
MODEL_KEYS = ("openrouter_model", "ollama_model", "whisper_model")


def code_files(skip: tuple[str, ...] = ()) -> list[Path]:
    return sorted(
        path
        for path in SRC.rglob("*.py")
        if "tests" not in path.relative_to(SRC).parts
        and path.relative_to(SRC).parts[0] not in skip
    )


def loaded_name(node: ast.Call) -> str:
    called = getattr(node.func, "attr", getattr(node.func, "id", ""))
    first = node.args[0] if node.args else None
    text = first.value if isinstance(first, ast.Constant) else ""
    return text if called in LOADERS and isinstance(text, str) else ""


def imported_modules(code: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.update({node.module, *(f"{node.module}.{alias.name}" for alias in node.names)})
        elif isinstance(node, ast.Call):
            names.add(loaded_name(node))
    return names


def model_clients(code: str) -> set[str]:
    names = imported_modules(code)
    return {
        client
        for client in MODEL_CLIENTS
        if any(name == client or name.startswith(f"{client}.") for name in names)
    }


def reads_environment(code: str) -> bool:
    used = {
        getattr(node, "attr", getattr(node, "id", "")) for node in ast.walk(ast.parse(code))
    }
    imported = {name.removeprefix("os.") for name in imported_modules(code)}
    return bool(ENVIRONMENT & (used | imported))


@pytest.mark.parametrize(
    "code",
    [
        "import ollama",
        "from ollama import Client",
        "import importlib\nimportlib.import_module('ollama')",
        "from importlib import import_module\nimport_module('openai.types')",
        "__import__('httpx')",
        "from google import genai",
        "from anthropic import Anthropic",
    ],
)
def test_each_way_to_load_a_model_client_is_seen(code: str) -> None:
    assert model_clients(code)


@pytest.mark.parametrize("code", ["import google.auth", "from gateway import llm", "x = 'ollama'"])
def test_another_import_is_no_model_client(code: str) -> None:
    assert not model_clients(code)


@pytest.mark.parametrize(
    "code",
    [
        "import os\nos.environ['A']",
        "from os import environ",
        "from os import getenv as read",
        "import os as system\nsystem.getenv('A')",
    ],
)
def test_each_way_to_read_the_environment_is_seen(code: str) -> None:
    assert reads_environment(code)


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


def test_only_gateway_imports_a_model_client() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in code_files(skip=("gateway",))
        if model_clients(path.read_text())
    ]
    assert offenders == []


def test_only_config_and_cli_read_the_environment() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in code_files(skip=("config", "cli"))
        if reads_environment(path.read_text())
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
