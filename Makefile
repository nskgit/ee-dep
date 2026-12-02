# Common tasks. Run "make" to list them.

PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
SOURCES := gist_api tests

# Version used to tag and label the image, read from pyproject.toml.
APP_VERSION ?= $(shell sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
export APP_VERSION

.DEFAULT_GOAL := help
.PHONY: help install serve test lint format security audit check build run stop clean

help: ## List the available tasks
	@awk -F ':.*## ' '/^[a-z]+:.*## / {printf "  make %-10s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Create the virtual environment and install dependencies
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -e ".[dev]"

serve: ## Run the API locally without Docker
	$(BIN)/gunicorn --bind 127.0.0.1:$${PORT:-8080} "gist_api.app:create_app()"

test: ## Run the unit tests
	LOG_FILE= $(BIN)/python -m pytest -v

lint: ## Check code style and formatting
	$(BIN)/ruff check $(SOURCES)
	$(BIN)/ruff format --check $(SOURCES)

format: ## Fix code style and formatting
	$(BIN)/ruff check --fix $(SOURCES)
	$(BIN)/ruff format $(SOURCES)

security: ## Scan the code for security issues
	$(BIN)/bandit --quiet --recursive gist_api

audit: ## Check dependencies for known vulnerabilities
	$(BIN)/pip-audit --skip-editable

check: lint test security audit ## Run all checks

build: ## Build the container image
	docker compose build

run: ## Build and start the container
	docker compose up --build

stop: ## Stop and remove the container
	docker compose down

clean: ## Remove caches, logs and the virtual environment
	rm -rf $(VENV) logs .pytest_cache .ruff_cache
	find $(SOURCES) -type d -name __pycache__ -exec rm -rf {} +
