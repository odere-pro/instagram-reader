.PHONY: help spec spec-openrouter doctor test lint eval-ingest eval-visual audit eval-spec check lint-code lint-structure lint-frontmatter lint-context lint-style lint-size lint-tests lint-layers lint-links lint-drift lint-pii privacy regcheck type
.DEFAULT_GOAL := help

RUNS ?= 3
ARGS ?=
REEL ?= $(URL)

reels = $(foreach reel,$(REEL),"$(reel)")
need_reel = $(if $(strip $(REEL)),,$(error Give a Reel ID or URL: make $@ REEL=<id or url>))

help:
	@printf 'Usage: make <command>\n\n'
	@printf '  %-16s %s\n' 'help' 'Show this list'
	@printf '  %-16s %s\n' 'spec' 'Turn each Reel into a spec with the local model'
	@printf '  %-16s %s\n' 'spec-openrouter' 'The same, but ask OpenRouter first (needs OPENROUTER_API_KEY)'
	@printf '  %-16s %s\n' 'doctor' 'Check the tools, the local model and the settings'
	@printf '  %-16s %s\n' 'test' 'Run the unit tests'
	@printf '  %-16s %s\n' 'lint' 'Run the lint'
	@printf '  %-16s %s\n' 'eval-ingest' 'Run the ingest eval on synthetic clips (Error 3: a voice is missing)'
	@printf '  %-16s %s\n' 'eval-visual' 'Run the infographic eval on painted frames'
	@printf '  %-16s %s\n' 'audit' 'List the frames of the written specs to check by eye'
	@printf '  %-16s %s\n' 'eval-spec' 'Run the spec eval with MODEL=<ref> or CHAIN=<n>'
	@printf '  %-16s %s\n' 'check' 'Run each gate in order: the one command before a commit'
	@printf '  %-16s %s\n' 'lint-code' 'Kit lint: no comments, module size and complexity'
	@printf '  %-16s %s\n' 'lint-structure' 'Kit lint: folders, AGENTS.md and TODO.md files'
	@printf '  %-16s %s\n' 'lint-frontmatter' 'Kit lint: the front matter of each Markdown file'
	@printf '  %-16s %s\n' 'lint-context' 'Kit check of the context layers and the file tables'
	@printf '  %-16s %s\n' 'lint-style' 'Kit lint: Simplified Technical English in Markdown'
	@printf '  %-16s %s\n' 'lint-size' 'Kit lint: 350 lines or fewer in each module'
	@printf '  %-16s %s\n' 'lint-tests' 'Kit lint: test rules'
	@printf '  %-16s %s\n' 'lint-layers' 'Import contracts of the layers'
	@printf '  %-16s %s\n' 'lint-links' 'Kit lint: each link, path and command in the docs'
	@printf '  %-16s %s\n' 'lint-drift' 'Kit lint: each cited line of the docs'
	@printf '  %-16s %s\n' 'lint-pii' 'Kit scan: personal data outside the test fixtures'
	@printf '  %-16s %s\n' 'privacy' 'Kit check: counts of personal data, secrets, hidden files and GDPR rules'
	@printf '  %-16s %s\n' 'regcheck' 'Kit review of the regulations in docs/regulations.yaml'
	@printf '  %-16s %s\n' 'type' 'Type check of src and evals with mypy'
	@printf '\nExamples:\n'
	@printf '    make spec REEL=<id>\n'
	@printf '    make spec REEL="<id> <id> <url>"\n'
	@printf '    make spec REEL=<id> ARGS="--no-comments --keep-media"\n'
	@printf '    make spec-openrouter REEL=<id>\n'
	@printf '    make eval-spec CHAIN=1\n'
	@printf '\nREEL takes one or more Reels, each an ID or a link. URL= is a second name for REEL=.\n'
	@printf 'Flags for ARGS: --no-comments, --keep-media, --cookies PATH, --verbose\n'
	@printf 'OPENROUTER_API_KEY comes from .env, from the shell or from a make parameter.\n'
	@printf 'Output: specs/<id>.md, specs/<id>.json, specs/<id>.evidence.txt. Logs: out/logs/\n'
	@printf 'Exit codes of reel2spec: 0 done, 1 a step failed, 2 Instagram asks for a login, 3 bad input or setup.\n'
	@printf 'make shows a code as "Error <n>". The lines Cause and Fix above it say what to do.\n'

spec:
	$(need_reel)uv run reel2spec $(reels) $(ARGS)

spec-openrouter:
	$(need_reel)uv run reel2spec $(reels) --openrouter $(ARGS)

doctor:
	uv run python -m cli.doctor

test:
	uv run pytest -q --cov-fail-under=98 --cov-report=json:out/coverage.json
	uv run python -m tests.module_coverage out/coverage.json

lint:
	uv run ruff check

check: lint lint-code lint-structure lint-frontmatter lint-context lint-style lint-size lint-tests lint-layers lint-links lint-drift lint-pii type test

lint-code:
	uv run python -m devkit_lints.lint_code

lint-structure:
	uv run python -m devkit_lints.lint_structure

lint-frontmatter:
	uv run python -m devkit_lints.lint_frontmatter

lint-context:
	uv run python -m devkit_context check

lint-style:
	uv run python -m devkit_lints.lint_style

lint-size:
	uv run python -m devkit_lints.lint_size

lint-tests:
	uv run python -m devkit_lints.lint_tests

lint-layers:
	uv run lint-imports

lint-links:
	uv run python -m devkit_lints.lint_links

lint-drift:
	uv run python -m devkit_lints.lint_drift

lint-pii:
	uv run python -m devkit_privacy.scan

privacy:
	uv run python -m devkit_privacy.check

regcheck:
	uv run python -m devkit_regcheck review --app .

type:
	uv run mypy src evals

eval-ingest:
	uv run python -m evals.ingest_eval

eval-visual:
	uv run python -m evals.visual_eval --runs $(RUNS)

audit:
	uv run python -m evals.spec_audit

eval-spec:
	PYTHONPATH=. uv run python -m devkit_evals.run --root evals --app reel2spec --task evals.task:run --scorer evals.scorers:score --models evals/models.yaml --runs $(RUNS) $(if $(CHAIN),--chain $(CHAIN)) $(if $(MODEL),--model $(MODEL))
