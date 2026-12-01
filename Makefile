.DEFAULT_GOAL := help
.PHONY: help setup hooks run cli test lint lint-fix format format-check check build clean

UV := uv
PYTHON := $(UV) run python
RUFF := $(UV) run ruff
ARGS ?= -h

help:
	@echo "Available targets:"
	@echo "  setup         Install dependencies with uv"
	@echo "  hooks         Install pre-commit hooks"
	@echo "  run           Launch the GTK GUI"
	@echo "  cli           Run CLI (e.g. make cli ARGS='status')"
	@echo "  test          Run unit tests"
	@echo "  lint          Check code with ruff"
	@echo "  lint-fix      Fix lint issues with ruff"
	@echo "  format        Format code with ruff"
	@echo "  format-check  Verify formatting with ruff"
	@echo "  check         Run lint, format check, and tests"
	@echo "  build         Build Nuitka binary (out/airctl.bin)"
	@echo "  clean         Remove build and cache artifacts"

setup:
	$(UV) sync

hooks:
	$(UV) run pre-commit install

run:
	$(UV) run airctl/main.py

cli:
	$(UV) run airctl/main.py $(ARGS)

test:
	$(PYTHON) -m unittest discover -s tests -v

lint:
	$(RUFF) check .

lint-fix:
	$(RUFF) check --fix .

format:
	$(RUFF) format .

format-check:
	$(RUFF) format --check .

check: lint format-check test

build:
	. .venv/bin/activate && ./scripts/build.sh

clean:
	rm -rf build dist out .ruff_cache airctl.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
