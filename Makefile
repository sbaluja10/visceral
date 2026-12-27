PYTHON ?= python3
FUZZ_CASES ?= 1000

.PHONY: test fuzz verify reference test-review-gate bench ci

test:
	blood --frozen check
	blood --frozen lint
	blood --frozen test --skip-tag verification

fuzz:
	blood --frozen test --engine vm --fuzz $(FUZZ_CASES) --skip-tag verification

verify:
	$(PYTHON) tests/verification/report.py

reference:
	$(PYTHON) tests/differential/reference.py

test-review-gate:
	$(PYTHON) -m unittest discover -s .agents/skills/pr-multi-model-review/scripts -p 'test_*.py' -v

bench:
	blood --frozen bench

ci: test fuzz reference test-review-gate verify

BASE ?= HEAD
.PHONY: compare bench-reference

compare:
	$(PYTHON) benchmarks/compare.py "$(BASE)"

bench-reference:
	$(PYTHON) -m benchmarks.reference
