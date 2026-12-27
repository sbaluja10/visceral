PYTHON ?= python3
FUZZ_CASES ?= 1000

.PHONY: test fuzz verify reference test-review-gate bench ci playground test-playground

test: test-review-gate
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

ci: test fuzz reference verify

playground:
	$(PYTHON) playground/build.py

test-playground: playground
	$(PYTHON) playground/test_browser.py

BASE ?= HEAD
.PHONY: compare bench-reference

compare:
	$(PYTHON) benchmarks/compare.py "$(BASE)"

bench-reference:
	$(PYTHON) -m benchmarks.reference
