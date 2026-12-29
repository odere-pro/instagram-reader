import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("RS-28")

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = ROOT / "docs" / "patterns.md"
CODE_REF = re.compile(r"`([\w./-]+\.py)::([\w.]+)`")


def code_refs(text: str) -> list[tuple[str, str]]:
    return CODE_REF.findall(text)


def defines(path: Path, dotted: str) -> bool:
    head, *rest = dotted.split(".")
    for node in ast.parse(path.read_text()).body:
        names = [node.name] if isinstance(node, ast.FunctionDef | ast.ClassDef) else []
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        if head not in names:
            continue
        if not rest:
            return True
        if isinstance(node, ast.ClassDef):
            return any(getattr(member, "name", None) == rest[0] for member in node.body)
    return False


def test_code_refs_reads_each_path_and_name() -> None:
    text = "`src/a.py::run` and `src/b.py::K.go` and `plain.py` and `src/c.md::x`"
    assert code_refs(text) == [("src/a.py", "run"), ("src/b.py", "K.go")]


def test_defines_finds_functions_classes_members_and_constants(tmp_path: Path) -> None:
    module = tmp_path / "m.py"
    module.write_text(
        "X = 1\nY: int = 2\n\n\ndef f() -> None: ...\n\n\nclass K:\n    def go(self) -> None: ...\n"
    )
    for name in ("X", "Y", "f", "K", "K.go"):
        assert defines(module, name)
    for name in ("Z", "K.stop", "f.inner"):
        assert not defines(module, name)


def test_each_code_ref_resolves() -> None:
    refs = code_refs(PATTERNS.read_text())
    assert len(refs) >= 10
    broken = [
        f"{path}::{name}"
        for path, name in refs
        if not (ROOT / path).is_file() or not defines(ROOT / path, name)
    ]
    assert broken == []
