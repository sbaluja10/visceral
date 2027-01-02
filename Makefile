PYTHON ?= python3
FUZZ_CASES ?= 1000

.PHONY: test fuzz fuzz-assurance verify reference test-review-gate bench bench-smoke ci exhaustive
.PHONY: iso-tables test-classifiers check-standard verify-models verify-library reference-examples
.PHONY: playground test-playground test-performance bench-wasm

test: test-review-gate test-classifiers test-performance
	$(PYTHON) -m unittest benchmarks.documents.test_adapter
	blood --frozen check
	blood --frozen lint
	blood --frozen test --skip-tag verification --skip-tag assurance

fuzz: fuzz-assurance
	blood --frozen test --engine vm --fuzz $(FUZZ_CASES) --skip-tag verification --skip-tag assurance

fuzz-assurance: exhaustive
	$(PYTHON) tests/differential/ascii85.py
	$(PYTHON) tests/differential/filter_chains.py

exhaustive:
	$(PYTHON) tests/fuzz/exhaustive.py

verify: verify-models verify-library

verify-models:
	$(PYTHON) tests/verification/report.py

verify-library:
	$(PYTHON) tests/verification/check_library.py

# Both jobs check the same tables. Only the reference job reads the standard.
iso-tables: check-standard test-classifiers

test-classifiers:
	$(PYTHON) tests/specification/iso_tables.py classifiers

check-standard:
	$(PYTHON) tests/specification/iso_tables.py standard

reference: reference-examples check-standard bench-reference

reference-examples:
	$(PYTHON) -m unittest benchmarks.documents.test_workloads
	$(PYTHON) tests/differential/reference.py
	$(PYTHON) tests/differential/page_tree.py

test-review-gate:
	$(PYTHON) -m unittest discover -s .agents/skills/pr-multi-model-review/scripts -p 'test_*.py' -v
	$(PYTHON) -m unittest discover -s tests/review -p 'test_*.py' -v

test-performance:
	$(PYTHON) -m unittest benchmarks.test_performance -v

bench-wasm:
	$(PYTHON) -m benchmarks.wasm

bench:
	blood --frozen bench

bench-smoke:
	blood --frozen bench --samples 8 --warmup-ms 30 --min-ms 60

.PHONY: corpus-smoke
corpus-smoke:
	$(PYTHON) -m unittest tests.corpus.test_corpus

# The hosted Blood job calls test directly and starts without pypdf.
ifeq ($(GITHUB_ACTIONS),true)
test: corpus-smoke
corpus-smoke: install-corpus-reference
.PHONY: install-corpus-reference
install-corpus-reference:
	$(PYTHON) -m pip install --require-hashes --only-binary=:all: -r tests/requirements.txt
endif

ci: test fuzz reference corpus-smoke verify bench-smoke

.PHONY: preflight
preflight: export BASE = origin/main
preflight:
	$(PYTHON) -m tests.ci.preflight

playground:
	$(PYTHON) playground/build.py

test-playground: playground
	$(PYTHON) playground/test_browser.py

BASE ?= HEAD
.PHONY: text-corpus
text-corpus:
	$(PYTHON) -m unittest tests.text_corpus.test_runner
	$(PYTHON) -m tests.text_corpus --base "$(BASE)"

.PHONY: compare bench-reference bench-documents-smoke

compare:
	$(PYTHON) benchmarks/compare.py "$(BASE)"

bench-reference:
	$(PYTHON) -m benchmarks.reference

bench-documents-smoke:
	$(PYTHON) -m unittest benchmarks.documents.test_engines
	$(PYTHON) -m benchmarks.documents --require visceral mupdf pdfium > .benchmarks/documents-smoke.json

.PHONY: boundary-demo
boundary-demo:
	BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --engine native -k 'boundary walkthrough'
	@echo "Open .reports/boundaries.html and press Play."

.PHONY: number-demo
number-demo:
	BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --engine native -k 'number kinds side by side'
	@echo "Open .reports/numbers.html and choose a word."
