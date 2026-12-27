# Visceral

Keep the parser in Blood. The Python reference tools are for testing only.
Use `blood guide` for language rules and `blood guide std` for signatures.
Run `blood check`, `blood lint` and `blood test` after editing Blood code.

Start a new feature with an example tied to an ISO 32000 clause. Keep its
expected output independent of the implementation under test. Record coverage
in [the specification tracker](docs/specification.md). Add a failing example
for each bug before fixing it.

Use [the benchmark skill](.agents/skills/pdf-benchmark/SKILL.md) for performance
comparisons. Keep fixture data synthetic or cleared for redistribution.
