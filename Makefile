.PHONY: help check

help:
	@echo "Available targets:"
	@echo "  make help   - show available commands"
	@echo "  make check  - run basic repository checks"

check:
	@test -f README.md
	@test -f CONTRIBUTING.md
	@test -f docs/architecture.md
	@test -f docs/newcomer-checklist.md
	@echo "Basic checks passed."
