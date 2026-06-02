APP_DIR := backend/apps/reps

.PHONY: help test test-verbose

help:
	@echo "Targets:"
	@echo "  make test          Run the framework-independent domain test suite"
	@echo "  make test-verbose  Same, with per-test output"

test:
	cd $(APP_DIR) && python3 -m unittest discover -s tests -t .

test-verbose:
	cd $(APP_DIR) && python3 -m unittest discover -s tests -t . -v
