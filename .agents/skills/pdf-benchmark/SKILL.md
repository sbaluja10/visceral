---
name: pdf-benchmark
description: Measure Visceral PDF feature and whole-parser performance against a local Git revision. Use for performance claims or regression investigations in this repository.
---

1. Read [the workload definitions](../../../benchmarks/README.md). Identify whether the change affects a feature, an end-to-end path or both. Check that the timed work and inputs match at both revisions.
2. Run `make ci PYTHON=.venv/bin/python` after `blood pkg fetch`. Establish correctness first. If a case differs, explain the disagreement before drawing any speed conclusion.
3. For uncommitted edits, use `make compare BASE=HEAD`. For a branch, use a trusted base such as `make compare BASE=origin/main`. This measures all native benchmarks in an exported snapshot and the working tree. New workloads have no historical baseline. Save the report from `.benchmarks/comparison.json` before repeating a run.
4. Report median, p95, throughput, peak RSS, allocations, hardware and compiler for comparable workloads. Repeat slowdowns over 5% on a quiet machine. Investigate sustained changes over 10% or extra allocations. Report changed workloads and noisy results separately.
5. Use `make bench-reference PYTHON=.venv/bin/python` only for the pypdf reference. Distinguish library decoder performance from full parser performance. A missing implementation has no measurement.
