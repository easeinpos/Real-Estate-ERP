ENGINE_DIR := backend/apps/reps
BFF_DIR := bff

.PHONY: help test test-engine test-bff run

help:
	@echo "Targets:"
	@echo "  make run          Start the BFF + frontend on http://127.0.0.1:8080"
	@echo "  make test         Run all suites (domain engine + BFF/gateway)"
	@echo "  make test-engine  Run the framework-independent domain engine tests"
	@echo "  make test-bff     Run the BFF + tenant-isolation + document tests"

test: test-engine test-bff

test-engine:
	cd $(ENGINE_DIR) && python3 -m unittest discover -s tests -t .

test-bff:
	cd $(BFF_DIR) && REPS_PBKDF2_ROUNDS=1 python3 -m unittest discover -s tests -t .

run:
	cd $(BFF_DIR) && python3 -m reps_bff
