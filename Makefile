CHECKS ?= lint typecheck test secrets
GITLEAKS ?= gitleaks
STAMP := .check-passed

.PHONY: check lint typecheck test secrets install frontend

check:
	@rm -f $(STAMP)
	@$(MAKE) --no-print-directory $(CHECKS)
	@if [ -n "$$(git status --porcelain)" ]; then \
		echo "checks passed, no stamp: commit the changes and run again"; \
	else \
		git rev-parse HEAD > $(STAMP); \
		echo "checks passed for $$(git rev-parse --short HEAD)"; \
	fi

lint:
	uvx ruff check backend
	uvx ruff format --check backend

typecheck:
	cd backend && .venv/bin/python -m mypy robodocs/llm robodocs/indexing/sources robodocs/config

test:
	cd backend && .venv/bin/python -m pytest -q -n auto -m "not real_llm"

secrets:
	@command -v $(GITLEAKS) >/dev/null || { echo "$(GITLEAKS) is not installed"; exit 1; }
	$(GITLEAKS) git --redact --no-banner .
	$(GITLEAKS) dir --redact --no-banner .

install:
	cd backend && uv sync --extra dev

frontend:
	cd frontend && npm ci
	cd frontend && npm run lint
	cd frontend && npm run format:check
	cd frontend && npm run test:unit
	cd frontend && npm run build
