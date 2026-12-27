# Proposed workflow for one PDF behaviour

Use one small behaviour per cycle. Keep the sample, expected bytes and test name fixed while changing the implementation.

| Check | Before implementation | After implementation | With a deliberate fault |
| --- | --- | --- | --- |
| Existing tests | Pass on the base revision | Pass | Unrelated tests still pass |
| Hand-written example and independent reference | Agree, or record the exact difference and ISO rule | Same answer | A changed answer fails the check |
| Finite model, when applicable | Safety and termination proved | Still proved | The expected property fails on the exact trace or cycle |
| New test of the Blood parser | Fails on the missing behaviour | Passes | The same defect fails it again |
| Implementation refinement | Fails on the wrong output or next state once the interface exists | Proved over the documented domain | The checker identifies the wrong step |
| Boundary cases and fuzzing | Save any reproducible failure | All saved cases pass within resource limits | A fixed example detects the boundary error |

## Worked example for a future literal string reader

ISO 32000-1 §7.3.4.2 requires an unescaped CRLF inside a literal string to produce one LF.
The input bytes for `(X\r\nY)` are `28 58 0d 0a 59 29`. The two escape sequences here denote actual CR and LF bytes.

1. **Record the rule.** Expect `58 0a 59` and a cursor just after the closing parenthesis. Keep the [pypdf discrepancy](specification.md#reference-checks) visible.
2. **Show the failure.** Call the real reader. Save the command, revision and observed bytes or error. If the interface is new, first make it compile and return an explicit unsupported result. Missing dependencies, compile errors and zero selected tests give no evidence.
3. **Implement and rerun.** Use the same input and assertion. Check the output and cursor after every step, including a CR and LF delivered separately. Also test CR alone, LF alone, escaped CRLF and an unfinished string.
4. **Check the test.** In an isolated copy, emit both CR and LF. Require the failing assertion to identify the extra CR. Keep a regression test and a deliberate fault that passes only when the expected violation occurs.
5. **Publish evidence.** Run `make ci PYTHON=.venv/bin/python`, measure the feature and update the [tracker](specification.md). Link the results for the exact revision in the draft PR. Follow the [review process](../AGENTS.md#pull-requests).

The sample and model already exist. The reader and its implementation proof are pending.
A model-only change can finish with its implementation column marked pending.

## Evidence to copy into a feature PR

- ISO clause, input bytes, expected output, cursor position and error policy
- Base revision, failing command, test name and observed mismatch
- Model alphabet, bounds, resource limits, fairness, state and transition counts, or why a different check applies
- Passing revision, same command, actual output and implementation proof scope
- Deliberate fault and the exact failure that caught it
- Boundary and fuzz results, replay cases, benchmark comparison, CI run and reviews

Keep the failing run as evidence. The submitted tests must pass with the correct code and detect the deliberate faults.
