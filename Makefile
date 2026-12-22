.DEFAULT_GOAL := check

SHELL := /bin/bash -euo pipefail

RUFF := uv tool run --exclude-newer 3d ruff
RUN_PYTHON := uv run --exclude-newer 3d --with pyyaml --with strictyaml --with skills-ref --with markdown-it-py python
PYTHON_FILES := $(wildcard scripts/*.py */scripts/*.py)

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
	$(RUN_PYTHON) -m unittest discover -s scripts

.PHONY: check-skills
check-skills:
	$(RUN_PYTHON) scripts/check_skills.py

.PHONY: check-config
check-config:
	DISABLE_TELEMETRY=1 bunx --minimum-release-age 3d skills add . --list
	uv tool run --exclude-newer 3d check-jsonschema --schemafile https://skills.sh/schemas/skills.sh.schema.json skills.sh.json

.PHONY: check-static
check-static: lint check-skills
	lefthook validate
	actionlint

.PHONY: check-static-fix
check-static-fix: lint-fix
	$(MAKE) check-static

.PHONY: check
check: check-static test check-config

.PHONY: check-fix
check-fix: lint-fix
	$(MAKE) check
