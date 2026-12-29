import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.req("RS-17")

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / ".claude" / "skills" / "reel-to-spec" / "SKILL.md"
README = ROOT / "README.md"


def test_skill_front_matter_and_command() -> None:
    text = SKILL.read_text()
    lines = text.splitlines()
    assert lines[0] == "---"
    assert lines[1] == "name: reel-to-spec"
    assert lines[2].startswith("description: ")
    assert lines[3] == "---"
    assert 'uv run reel2spec "<reel>"' in text
    assert "specs/<id>.md" in text


def test_skill_stops_on_exit_2_and_names_cookies() -> None:
    text = SKILL.read_text()
    assert "exit" in text and "2" in text
    assert "--cookies" in text


def test_readme_setup() -> None:
    text = README.read_text()
    for needle in ("uv sync", "ffmpeg", "ollama pull gemma4:26b", "OPENROUTER_API_KEY"):
        assert needle in text


def test_readme_owner_actions() -> None:
    text = README.read_text()
    needles = (
        "## Owner actions",
        "cookies",
        "make eval-ingest",
        "make eval-spec CHAIN=1",
        "thresholds.yaml",
    )
    for needle in needles:
        assert needle in text


def test_readme_data_leaving_machine() -> None:
    text = README.read_text()
    assert "## Data that leaves the machine" in text
    assert "Instagram" in text
    assert "16 frames" in text
    assert "--local" in text


def test_readme_live_checklist() -> None:
    text = README.read_text()
    assert "## Live checklist" in text
    assert "3 to 5" in text
    assert "work/" in text


AGENTS = ROOT / "AGENTS.md"
SPEC = ROOT / "docs" / "spec.md"
TASKS = ROOT / "TASKS.md"
CARDS = ROOT / "docs" / "delivery" / "design"


def test_readme_shows_the_make_commands_and_the_reel_forms() -> None:
    text = README.read_text()
    needles = (
        "make spec REEL=<id>",
        'make spec REEL="<id> <id> <url>"',
        "make spec-openrouter REEL=<id>",
        "make doctor",
        "make help",
        "--openrouter",
        "an ID or a link",
    )
    for needle in needles:
        assert needle in text


def test_readme_names_the_key_places_and_recommends_dot_env() -> None:
    text = README.read_text()
    assert ".env.example" in text
    assert "shell history" in text
    assert "does not read a `.env` file" not in text


def test_readme_gives_each_exit_code_the_error_block_and_the_log() -> None:
    text = README.read_text()
    for code in ("Exit code 0", "Exit code 1", "Exit code 2", "Exit code 3"):
        assert code in text
    for needle in ("  Cause: ", "  Fix:   ", "  Log:   ", "out/logs/", "Summary: "):
        assert needle in text


def test_readme_says_that_the_local_model_is_the_default() -> None:
    text = README.read_text()
    assert "The local model is the default" in text


def test_skill_takes_ids_and_lists_and_knows_exit_3() -> None:
    text = SKILL.read_text()
    assert "an ID or a URL" in text
    assert "--openrouter" in text
    assert "exits 3" in text


def test_agents_lists_the_new_commands_and_requirements() -> None:
    text = AGENTS.read_text()
    assert "| `docs/spec.md` | Each requirement with its `RS` ID" in text
    commands = ("make help", "make spec REEL=<id>", "make spec-openrouter REEL=<id>", "make doctor")
    for needle in commands:
        assert needle in text


def test_spec_holds_the_new_requirements_and_no_old_flag_rule() -> None:
    text = SPEC.read_text()
    rows = ("| RS-18 |", "| RS-19 |", "| RS-20 |")
    for needle in (*rows, "`--openrouter`", "`.env`", "`MissingKey`"):
        assert needle in text
    assert "Never a file value" not in text
    assert "when `local` is true" not in text


def test_the_kit_commit_in_pyproject_matches_the_spec() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text()
    pinned = set(re.findall(r"agentic-dev-kit@([0-9a-f]{40})", pyproject))
    stated = set(re.findall(r"\b[0-9a-f]{40}\b", SPEC.read_text()))
    assert len(pinned) == 1
    assert pinned <= stated


KIT_REF = "26629179aa2fb3469ef67866c217beeb2713dc02"
KIT_PLUGINS = ("eval-kit", "gateway-guard", "house-rules", "pii-guard", "reg-check", "team-build")
UI_REF = "ac0d61ff61e6b90cc6bbf1aecd0a4251f2bb4da8"
MARKETPLACES = {
    "agentic-dev-kit": ("odere-pro/agentic-dev-kit", KIT_REF),
    "ui-components-marketplace": ("odere-pro/ui-components-marketplace", UI_REF),
}
UI_PLUGINS = ("astro-kit", "design-principles", "storybook-kit")
PLUGINS = {f"{name}@agentic-dev-kit" for name in KIT_PLUGINS} | {
    f"{name}@ui-components-marketplace" for name in UI_PLUGINS
}
ADR_DIR = ROOT / "docs" / "adr"
ADRS = ("0001-feature-packages.md", "0002-ports-codes-and-config-at-the-boundary.md")


@pytest.mark.req("RS-28")
def test_lefthook_runs_the_staged_checks_and_the_push_gate() -> None:
    text = (ROOT / "lefthook.yml").read_text()
    assert "pre-commit:" in text
    assert "pre-push:" in text
    needles = ("ruff check", "lint_code", "lint_frontmatter", "lint_structure", "{staged_files}")
    for needle in needles:
        assert needle in text
    assert "make check" in text


@pytest.mark.req("RS-28")
def test_settings_pin_each_marketplace_and_keep_plugins_and_the_stop_hook() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    known = {name: item["source"] for name, item in settings["extraKnownMarketplaces"].items()}
    assert known == {
        name: {"source": "github", "repo": repo, "ref": ref}
        for name, (repo, ref) in MARKETPLACES.items()
    }
    assert settings["enabledPlugins"] == dict.fromkeys(PLUGINS, True)
    assert "hooks" in settings or "stop_check" in (ROOT / "devkit.toml").read_text()


@pytest.mark.req("RS-28")
@pytest.mark.parametrize("name", ADRS)
def test_each_adr_gives_the_decision_and_an_enforcement_table(name: str) -> None:
    text = (ADR_DIR / name).read_text()
    assert "## Decision" in text
    assert "## Enforcement" in text
    table = text.split("## Enforcement", 1)[1]
    assert "| Rule | Gate | Fails when |" in table
    assert len([line for line in table.splitlines() if line.startswith("| ")]) >= 4


@pytest.mark.req("RS-28")
def test_retro_record_gives_each_cause_and_countermeasure() -> None:
    text = (ROOT / "docs" / "retro" / "2026-12-21-structure-drift.md").read_text()
    assert "tags: [record, " in text.split("\n---\n", 1)[0]
    assert "## Countermeasures" in text
    for number in range(1, 7):
        assert f"{number}. **" in text


@pytest.mark.req("RS-28")
def test_research_file_moved_and_spec_points_at_the_layout_home() -> None:
    name = "Instagram_Reel_to_Research_Spec_Open_Source_Tools_and_a_Minimal.md"
    assert (ROOT / "docs" / "research" / name).is_file()
    assert not (ROOT / name).exists()
    assert f"docs/research/{name}" in AGENTS.read_text()
    assert "src/AGENTS.md" in SPEC.read_text().split("## Data types", 1)[0]


@pytest.mark.req("RS-28")
def test_no_markdown_link_is_dead() -> None:
    link = re.compile(r"\]\((?!https?:|#|mailto:)([^)#\s]+)")
    dead = []
    for path in [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]:
        for target in link.findall(path.read_text()):
            if not (path.parent / target).exists():
                dead.append(f"{path.relative_to(ROOT)}: {target}")
    assert dead == []


def test_each_new_task_has_a_row_and_a_design_card() -> None:
    text = TASKS.read_text()
    rows = re.findall(r"^\| T(\d+) \|", text, re.MULTILINE)
    assert f"**Bottom line:** {len(rows)} tasks" in text
    for number in (18, 19, 20):
        assert f"| T{number} |" in text
        card = (CARDS / f"T{number}.md").read_text()
        if card.startswith("---\n"):
            card = card.split("\n---\n", 1)[1].lstrip("\n")
        assert card.startswith(f"# T{number} design: ")
        assert "**Bottom line:**" in card
        assert f"RS-{number}.1" in card


def test_the_readme_gives_each_step_of_the_pipeline_with_one_total() -> None:
    steps = re.findall(r"^\[(\d)/(\d)\] ", README.read_text(), re.MULTILINE)
    first_run = steps[:7]
    assert [int(number) for number, _ in first_run] == list(range(1, 8))
    assert {total for _, total in steps} == {"7"}


@pytest.mark.parametrize("path", [README, SKILL], ids=["readme", "skill"])
def test_each_example_puts_a_link_in_quotes(path: Path) -> None:
    text = path.read_text()
    assert "?igsh=" in text
    assert "reel2spec <reel>" not in text.replace("`reel2spec <reel>` turns", "")
    for link in re.finditer(r"https://www\.instagram\.com/\S*\?igsh=", text):
        assert text[link.start() - 1] == '"'


def test_the_readme_names_each_host_that_a_local_run_asks() -> None:
    section = README.read_text().split("## Data that leaves the machine", 1)[1]
    section = section.split("\n## ", 1)[0]
    assert "Instagram" in section
    assert "huggingface.co" in section
    assert "only the Instagram fetch" not in section


@pytest.mark.req("RS-16")
def test_the_spec_points_at_the_bars_and_the_cases_and_copies_no_number() -> None:
    text = SPEC.read_text()
    assert "`evals/reel2spec/eval/thresholds.yaml` is the one home of each bar" in text
    assert "`evals/ingest/thresholds.yaml` is the one home of each bar" in text
    assert not re.search(r"^\| `\w+` \| (?:min|max) ", text, re.MULTILINE)
    assert not re.search(r"split holds \d+ cases", text)


@pytest.mark.req("RS-26")
def test_the_adr_names_no_prompt_label() -> None:
    assert "spec-v" not in (ADR_DIR / ADRS[1]).read_text()
