# Parser feature development

Follow this workflow for each new behaviour or bug fix. Work on one behaviour at a time. Keep the test name, input, expected bytes and assertions fixed across the failing, passing and deliberately broken runs.

## Model-only changes

If only the model changes, [specify the behaviour](#1-specify-the-behaviour) and [prove the model](#3-prove-the-model). Update the [specification tracker](specification.md). Mark the implementation proof pending wherever the real parser has yet to be verified.

Follow the [publication instructions](#7-measure-and-publish) and include the [evidence](#evidence-to-copy-into-a-feature-pr) available for the model. Parser tests and timings for code that does not yet exist stay pending.

## 1. Specify the behaviour

Start with [a passing baseline](../tests/README.md) and the applicable ISO 32000-1 clause. Write the input and expected result by hand, including raw string bytes, cursor position and error policy. Follow the [case and fixture instructions](specification.md#adding-a-concrete-case) to check the example against an independent reference.

For reading quality, start with a visible failure in the installed product.
Record the affected physical page and expected words, order or complete
row independently of parser output. Minimize the cause to a redistributable
case and keep the original publisher check when possible. See the
[reading evaluation and holdout procedure](wheels.md#check-reading-quality-on-publisher-pdfs).
Preserve decoded codes and source spans when changing presentation.

## 2. Show the failure

Write a Blood test that calls the real parser with the example from step 1. For a new interface, first make it compile and return an explicit unsupported result.

Run the test before implementing the behaviour. It must fail on the intended mismatch. A build error, missing dependency, skipped test or empty selection gives no evidence. Save the failing run.

Use one focused selector for the failing, passing and deliberate-fault runs. For example, the [literal string case](#worked-example-for-the-literal-string-reader) uses

```sh
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --engine native -k 'literal example · unescaped CRLF emits one LF'
```

Confirm the named test executed each time. Keep heavy builds, fuzzing, proofs, browser runs and benchmarks on temporary [Boat workers](../AGENTS.md#where-to-run-work) created with `--no-env`. Reuse a worker across related runs and transfer only the required files and edits.

## 3. Prove the model

Where a meaningful finite abstraction exists, add or extend an independent model. Follow the [proof rules](../tests/verification/README.md#proof-rules), including the intentional fault and its exact counterexample. If a property needs a different method, document why and how you will check it.

## 4. Implement and rerun

Implement the behaviour in Blood. Rerun the same command from step 2. The test must now pass. Exercise boundary cases, fuzz the affected inputs and keep reproducible failures as regression tests.

## 5. Verify the implementation

Follow the [implementation proof instructions](../tests/verification/README.md#adding-implementation-proofs) to compare the actual output and next state with the model at each step. For a property outside the model, run the alternative check from step 3. Record model and implementation coverage separately in the [specification tracker](specification.md).

## 6. Check that the test catches the defect

In an isolated copy, reintroduce the original bug. For a new feature, introduce a fault that breaks the rule from step 1. Rerun the same parser test and confirm it fails on the intended assertion. Record the mismatch, discard the copy and confirm the test passes on the correct code.

This edit is temporary. Keep the deliberate faults from the model and implementation proofs in the verification suite. Those checks pass only when they detect the expected violation.

For observable behaviour, extend the [browser playground](../playground/README.md) in the same change.
Show the real Blood output, link it back to the input bytes and add a browser test.
Keep the reference and proof suites independent. Document any WebAssembly limitation.

## 7. Measure and publish

For a parser change, add a [focused benchmark](../benchmarks/README.md#adding-workloads) and include the feature in the whole-parser workload when available. Follow the [benchmark skill](../.agents/skills/pdf-benchmark/SKILL.md) for comparisons.

For parser and model changes, run `make preflight` before each push. Follow the [validation guide](../tests/README.md) to reuse unchanged evidence and rerun affected checks. The [PR workflow](../.agents/skills/pr-multi-model-review/SKILL.md) requires an independent Astra review and full hosted checks before merge.

## Worked example for the literal string reader

ISO 32000-1 §7.3.4.2 requires one LF for an unescaped CRLF inside a literal string. In `(X\r\nY)`, the notation `\r\n` represents an actual carriage return and line feed. The input bytes are `28 58 0d 0a 59 29`. See the [reference discrepancy](specification.md#reference-checks), [reader test](../tests/specification/literal_tests.blood) and [implementation proof](../tests/verification/README.md#literal-refinement).

| Run | Expected observation |
| --- | --- |
| Step 2, before implementation | The parser test fails because the reader reports unsupported input or returns the wrong bytes. |
| Step 4, after implementation | The reader returns `58 0a 59` and stops just after the closing parenthesis, even when CR and LF arrive separately. |
| Step 6, with a deliberate fault | Returning both CR and LF produces `58 0d 0a 59`. The same test identifies the extra CR. |

Also exercise CR alone, LF alone, escaped CRLF and an unfinished string.

## Evidence to copy into a feature PR

- ISO clause, input bytes, expected output, cursor position and error policy
- Test name, command, revision and observed result for each of the three runs, including the deliberate edit and the exact failure it triggered
- Model assumptions, bounds, state and transition counts, counterexample and implementation proof scope, or the reason and result for an alternative check
- Boundary cases, fuzz results, replay cases and benchmark comparison

Keep the failing runs as evidence. Submit the correct implementation with all tests passing.
