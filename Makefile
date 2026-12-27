.PHONY: help sync serve run scholar test test-all optimize-images

.DEFAULT_GOAL := help

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

sync: ## Sync Python dependencies with uv
	uv sync

serve: ## Start the Flask dev server at http://127.0.0.1:5000
	uv run python app.py

run: serve ## Alias for serve

scholar: ## Update Google Scholar stats (data/stats/gscholar.json)
	uv run --group stats python scripts/run_scholarly.py

test: ## Run smoke and data-integrity tests (fast, no browser)
	uv run pytest -m "not e2e"

test-all: ## Run all tests including Playwright E2E in parallel
	uv run pytest -n 4 --dist worksteal

optimize-images: ## Regenerate WebP image derivatives in static/img/opt/
	uv run python scripts/optimize_images.py
