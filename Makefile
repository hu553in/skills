.DEFAULT_GOAL := check

SHELL := /bin/bash -euo pipefail

.PHONY: install-deps
install-deps:
	uv sync --all-groups --locked

.PHONY: lint
lint:
	bun fmt --check
	uv run --locked ruff check
	uv run --locked ruff format --check

.PHONY: lint-fix
lint-fix:
	bun fmt
	uv run --locked ruff check --fix
	uv run --locked ruff format

.PHONY: test
test:
	uv run --locked python -m unittest discover -s scripts

.PHONY: check-types
check-types:
	uv run --locked ty check .

.PHONY: check-skills
check-skills:
	uv run --locked python scripts/check_skills.py

.PHONY: check-vulns
check-vulns:
	uv run --locked pysentry-rs .

.PHONY: check-config
check-config:
	DISABLE_TELEMETRY=1 bunx --minimum-release-age 3d skills add . --list
	uv run --locked check-jsonschema --schemafile https://skills.sh/schemas/skills.sh.schema.json skills.sh.json

.PHONY: check-static
check-static: lint check-types check-skills
	lefthook validate
	actionlint

.PHONY: check-static-fix
check-static-fix: lint-fix
	$(MAKE) check-static

.PHONY: check
check: check-static check-vulns test check-config

.PHONY: check-fix
check-fix: lint-fix
	$(MAKE) check
