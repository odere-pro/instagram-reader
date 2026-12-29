import subprocess
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("RS-20")

ROOT = Path(__file__).resolve().parent.parent
URL = "https://www.instagram.com/reel/abc123/?share=x1&y=2"
REELS = f"abc123 {URL} def456"


def make(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["make", "--no-print-directory", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def phony_targets() -> list[str]:
    lines = (ROOT / "Makefile").read_text(encoding="utf-8").splitlines()
    phony = next(line for line in lines if line.startswith(".PHONY:"))
    return phony.removeprefix(".PHONY:").split()


def help_rows(output: str) -> list[list[str]]:
    return [
        line.split()
        for line in output.splitlines()
        if line.startswith("  ") and not line.startswith("   ")
    ]


def test_plain_make_shows_the_help() -> None:
    plain = make("-n")
    assert plain.returncode == 0
    assert "Usage: make" in plain.stdout
    assert plain.stdout == make("-n", "help").stdout


def test_help_lists_each_target_with_a_text() -> None:
    result = make("help")
    targets = phony_targets()
    assert {"help", "spec", "spec-openrouter", "doctor", "test", "lint"} <= set(targets)
    rows = help_rows(result.stdout)
    assert [row[0] for row in rows] == targets
    assert all(len(row) >= 3 for row in rows)


def test_help_shows_how_to_pass_the_url_and_the_flags() -> None:
    text = make("help").stdout
    assert "make spec REEL=" in text
    assert "make spec-openrouter REEL=" in text
    assert "OPENROUTER_API_KEY" in text and ".env" in text
    assert "ARGS=" in text
    for flag in ("--no-comments", "--keep-media", "--cookies", "--verbose"):
        assert flag in text
    assert "specs/<id>.md" in text


def test_spec_runs_one_reel_with_no_model_flag() -> None:
    result = make("-n", "spec", "REEL=abc123")
    assert result.returncode == 0
    assert result.stdout.strip() == 'uv run reel2spec "abc123"'


def test_spec_quotes_each_reel_of_a_list() -> None:
    result = make("-n", "spec", f"REEL={REELS}")
    assert result.returncode == 0
    assert result.stdout.strip() == f'uv run reel2spec "abc123" "{URL}" "def456"'


def test_url_is_a_second_name_for_reel() -> None:
    result = make("-n", "spec", f"URL={URL}")
    assert result.stdout.strip() == f'uv run reel2spec "{URL}"'


def test_spec_passes_extra_flags() -> None:
    result = make("-n", "spec", "REEL=abc123", "ARGS=--no-comments --keep-media")
    assert result.returncode == 0
    assert result.stdout.strip() == 'uv run reel2spec "abc123" --no-comments --keep-media'


def test_spec_openrouter_adds_the_openrouter_flag() -> None:
    result = make("-n", "spec-openrouter", f"REEL={REELS}", "ARGS=--verbose")
    assert result.returncode == 0
    assert (
        result.stdout.strip()
        == f'uv run reel2spec "abc123" "{URL}" "def456" --openrouter --verbose'
    )


def test_spec_with_no_reel_fails_and_names_the_variable() -> None:
    for target in ("spec", "spec-openrouter"):
        for extra in ([], ["REEL="], ["REEL=  "]):
            result = make("-n", target, *extra)
            assert result.returncode != 0
            assert f"make {target} REEL=" in result.stderr
            assert "uv run" not in result.stdout


FAKE_UV = """#!/bin/sh
if [ -n "$OPENROUTER_API_KEY" ]; then echo KEY_SET; else echo KEY_NOT_SET; fi
"""


def make_with_fake_uv(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    import os

    fake = tmp_path / "uv"
    fake.write_text(FAKE_UV)
    fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
    env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
    return subprocess.run(  # noqa: S603
        ["make", "--no-print-directory", *args],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_key_parameter_reaches_the_command_and_is_never_printed(tmp_path: Path) -> None:
    result = make_with_fake_uv(
        tmp_path, "spec-openrouter", "REEL=abc123", "OPENROUTER_API_KEY=k-param-9"
    )
    assert result.returncode == 0
    assert "KEY_SET" in result.stdout
    assert "k-param-9" not in result.stdout + result.stderr


def test_no_key_parameter_gives_no_key(tmp_path: Path) -> None:
    result = make_with_fake_uv(tmp_path, "spec-openrouter", "REEL=abc123")
    assert "KEY_NOT_SET" in result.stdout


def test_dry_run_never_shows_the_key() -> None:
    result = make("-n", "spec-openrouter", "REEL=abc123", "OPENROUTER_API_KEY=k-param-9")
    assert "k-param-9" not in result.stdout + result.stderr


CHECK_TARGETS = [
    "lint",
    "lint-code",
    "lint-structure",
    "lint-frontmatter",
    "lint-context",
    "lint-style",
    "lint-size",
    "lint-tests",
    "lint-layers",
    "lint-links",
    "lint-drift",
    "lint-pii",
    "type",
    "test",
]


def test_check_runs_each_gate_in_order() -> None:
    result = make("-n", "check")
    assert result.returncode == 0
    commands = [line for line in result.stdout.splitlines() if line.strip()]
    assert commands == [
        "uv run ruff check",
        "uv run python -m devkit_lints.lint_code",
        "uv run python -m devkit_lints.lint_structure",
        "uv run python -m devkit_lints.lint_frontmatter",
        "uv run python -m devkit_context check",
        "uv run python -m devkit_lints.lint_style",
        "uv run python -m devkit_lints.lint_size",
        "uv run python -m devkit_lints.lint_tests",
        "uv run lint-imports",
        "uv run python -m devkit_lints.lint_links",
        "uv run python -m devkit_lints.lint_drift",
        "uv run python -m devkit_privacy.scan",
        "uv run mypy src evals",
        "uv run pytest -q --cov-fail-under=98 --cov-report=json:out/coverage.json",
        "uv run python -m tests.module_coverage out/coverage.json",
    ]


def test_check_depends_on_the_targets_in_order() -> None:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    rule = next(line for line in text.splitlines() if line.startswith("check:"))
    assert rule.removeprefix("check:").split() == CHECK_TARGETS


def test_help_lists_check_and_each_new_target() -> None:
    targets = phony_targets()
    assert {"check", *CHECK_TARGETS} <= set(targets)
    rows = help_rows(make("help").stdout)
    assert {"check", *CHECK_TARGETS} <= {row[0] for row in rows}


def test_devkit_toml_holds_the_gate_settings() -> None:
    config = tomllib.loads((ROOT / "devkit.toml").read_text(encoding="utf-8"))
    assert config["structure"] == {"roots": ["src"], "fixed": ["evals", "tests"], "tests": "folder"}
    for section in ("frontmatter", "lints", "context", "hooks"):
        assert section in config
    assert config["lints"]["code_comments"] == "ban"
    assert config["lints"]["max_module_lines"] == 350
    assert config["lints"]["max_complexity"] == 10
    assert "worktrees" in config["lints"]["skip"]
    assert config["hooks"]["stop_check"] is True


def test_verify_runs_the_project_tests_and_the_full_gate() -> None:
    verify = tomllib.loads((ROOT / "devkit.toml").read_text(encoding="utf-8"))["verify"]
    assert verify["full"] == "make check"
    assert "uv run pytest -q --no-cov" in verify["python"]
    commands = [line for value in verify.values() if isinstance(value, list) for line in value]
    targets = {line.split()[1] for line in commands if line.startswith("make ")}
    assert targets <= set(phony_targets())


def test_pyproject_pins_the_kit_and_the_gate_tools() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dev = " ".join(project["dependency-groups"]["dev"])
    for name in ("import-linter", "lefthook", "mypy", "pytest-cov", "pytest-socket"):
        assert name in dev
    assert "agentic-dev-kit @ git+https://github.com/odere-pro/agentic-dev-kit@" in dev


def test_doctor_runs_the_health_check() -> None:
    result = make("-n", "doctor")
    assert result.returncode == 0
    assert result.stdout.strip() == "uv run python -m cli.doctor"
