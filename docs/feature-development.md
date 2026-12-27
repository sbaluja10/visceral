# Parser feature development

Follow this workflow for each new behaviour or bug fix. Work on one behaviour at a time. Keep the test name, input, expected bytes and assertions fixed across the failing, passing and deliberately broken runs.

For a model-only change, follow steps 1 and 3 and the publication instructions in step 7. Mark the implementation proof pending in the [specification tracker](specification.md). Report only the evidence available for the model.

## 1. Specify the behaviour

Start with [a passing baseline](../tests/README.md) and the applicable ISO 32000-1 clause. Write the input and expected result by hand, including raw string bytes, cursor position and error policy. Follow the [case and fixture instructions](specification.md#adding-a-concrete-case) to check the example against an independent reference.

## 2. Show the failure

Run the new test against the real Blood parser before implementing the behaviour. The test must fail on the intended mismatch. For a new interface, first make it compile and return an explicit unsupported result. A build error, missing dependency, skipped test or empty selection gives no evidence. Save the failing run.

## 3. Prove the model

Where a meaningful finite abstraction exists, add or extend an independent model. Follow the [proof rules](../tests/verification/README.md#proof-rules), including the intentional fault and its exact counterexample. If a property needs a different method, document why and how you will check it.

## 4. Implement and rerun

Implement the behaviour in Blood. Rerun the same command from step 2. The test must now pass. Exercise boundary cases, fuzz the affected inputs and keep reproducible failures as regression tests.

## 5. Verify the implementation

Follow the [implementation proof instructions](../tests/verification/README.md#adding-implementation-proofs) to compare the actual output and next state with the model at each step. For a property outside the model, run the alternative check from step 3. Record model and implementation coverage separately in the [specification tracker](specification.md).

## 6. Check that the test catches the defect

In an isolated copy, reintroduce the defect. The same parser test must fail again for the expected reason. Record which assertion failed. Restore the correct code and confirm the test passes.

## 7. Measure and publish

Add a [focused benchmark](../benchmarks/README.md#adding-workloads) and include the feature in the whole-parser workload when available. Follow the [benchmark skill](../.agents/skills/pdf-benchmark/SKILL.md) for comparisons. Use the [PR review and publication workflow](../.agents/skills/pr-multi-model-review/SKILL.md) for final validation, the draft PR and independent reviews.

## Worked example for a future literal string reader

ISO 32000-1 §7.3.4.2 requires one LF for an unescaped CRLF inside a literal string. The input `(X\r\nY)` contains the bytes `28 58 0d 0a 59 29`. The [reference discrepancy](specification.md#reference-checks) and model already exist. The reader and implementation proof are pending.

| Run | Expected observation |
| --- | --- |
| Before implementation | The parser test fails because the reader reports unsupported input or returns the wrong bytes. |
| After implementation | The reader returns `58 0a 59` and stops just after the closing parenthesis, even when CR and LF arrive separately. |
| With a deliberate fault | Returning both CR and LF produces `58 0d 0a 59`. The same test identifies the extra CR. |

Also exercise CR alone, LF alone, escaped CRLF and an unfinished string.

## Evidence to copy into a feature PR

- ISO clause, input bytes, expected output, cursor position and error policy
- Test name, command, revision and observed result for each of the three runs, including the deliberate edit and the exact failure it triggered
- Model assumptions, bounds, state and transition counts, counterexample and implementation proof scope, or the reason and result for an alternative check
- Boundary cases, fuzz results, replay cases and benchmark comparison

Keep the failing runs as evidence. Submit the correct implementation with all tests passing.
