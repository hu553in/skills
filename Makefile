.DEFAULT_GOAL := check

ACTIONLINT := bunx --minimum-release-age 259200 github-actionlint
RUFF := uvx --exclude-newer 3d ruff
UV_PYTHON := uv run --exclude-newer 3d --with pyyaml --with skills-ref --with markdown-it-py python
PYTHON_FILES := scripts/*.py $(wildcard */scripts/*.py)

.PHONY: lint
lint:
	bun fmt --check
	$(RUFF) check $(PYTHON_FILES)
	$(RUFF) format --check $(PYTHON_FILES)

.PHONY: lint-fix
lint-fix:
	bun fmt
	$(RUFF) check --fix $(PYTHON_FILES)
	$(RUFF) format $(PYTHON_FILES)

.PHONY: test
test:
	$(UV_PYTHON) -m unittest discover -s scripts

.PHONY: check-config
check-config:
	bunx --minimum-release-age 259200 lefthook validate
	DISABLE_TELEMETRY=1 bunx --minimum-release-age 259200 skills add . --list
	uvx --exclude-newer 3d check-jsonschema --schemafile https://skills.sh/schemas/skills.sh.schema.json skills.sh.json
	$(UV_PYTHON) scripts/check_skills.py

.PHONY: check-workflows
check-workflows:
	$(ACTIONLINT)

.PHONY: check
check: lint test check-config check-workflows

.PHONY: check-fix
check-fix: lint-fix
	$(MAKE) check
