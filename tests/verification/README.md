# Formal verification

**Eight finite models have safety and liveness proofs. Implementation checks cover the three byte predicates, the outer scanner step, plain token transitions, short number tokens and bounded TJ array assembly.**

For changes to a model alone, follow the [model-only workflow](../../docs/feature-development.md#model-only-changes) and record coverage in the [specification tracker](../../docs/specification.md).

The models take their rules from [ISO 32000-1:2008, PDF 1.7](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf). They share no parser code, example outputs, pypdf calls or input files with the other tests. They answer a narrow question. Given these states, possible inputs and rules, can any reachable state or infinite execution break a stated property?

## Reproduce a proof

```sh
blood pkg fetch
make verify
# Run the models and independent traversal without the library self-tests
make verify-models
# Narrow a failure to one model
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k literal
# Compare the actual byte predicates with the lexical model
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k 'refinement byte classes'
# Compare scanner outputs and state, then replay byte pairs through the range API
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k 'boundary'
# Check the TJ array model and implementation with prevalidated string events
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k 'TJ arrays'
# Check the number model and actual reader on the same short spellings
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k numbers
```

The [runner](report.py) disables the verdict cache. It writes measurements to `.reports/verification/models.json` and the full output to `.reports/verification/witnesses.log`. GitHub Actions publishes both as **verification-report** for 30 days, including the log if an obligation fails. Per-model time measures safety exploration and liveness together using the monotonic clock. The command time also includes compilation, startup, negative controls and the independent traversal.

| Model | ISO 32000-1 clauses | Reachable states | Transitions | Implementation refinement |
| --- | --- | ---: | ---: | --- |
| [Lexical boundaries](lexical_tests.blood) | 7.2.2–3 | 775 | 1,543 | [Byte classes](#byte-classification-refinement) and [scanner step](#scanner-refinement) |
| [Plain tokens](plain_model_tests.blood) | 7.2.2, 7.3.3–5 | 7 | 1,287 | [Byte transition and EOF](#plain-token-refinement) |
| [Numbers](number_tests.blood) | 7.3.3 | 9,447 | 18,777 | [Short tokens](#number-refinement) |
| [Literal strings](literal_tests.blood) | 7.3.4.2 | 4,730 | 9,005 | Pending |
| [Operators](operator_tests.blood) | 7.8.2, 9.3.1, 9.4.1–3 | 1,176 | 2,184 | Pending |
| [Progress](progress_tests.blood) | 7.2, 7.8.2 and local recovery policy | 22 | 38 | Pending |
| [Streams](stream_tests.blood) | 7.3.8.1–2, 7.4 and local budget policy | 942 | 1,548 | Pending |
| [TJ arrays](tj_model_tests.blood) | 7.3.6, 9.4.3 | 937 | 1,872 | [Assembly with supplied strings](#tj-array-refinement) |
| **Model totals** | | **18,036** | **36,254** | |

These are eight separate proofs. The totals include observation and terminal steps. They do not measure PDF coverage, test-case counts, or the states of a combined parser.

## Byte classification refinement

The [refinement test](byte_class_tests.blood) calls the [three real predicates](../../src/byte_class.blood) for §7.2.2 Tables 1–2. Its separate graph has **1 state and 256 transitions**, one self-loop per unsigned byte. Every input is legal. There is no EOF action, stuttering, fairness assumption or multi-step liveness obligation. The functions have no persistent state. The snapshot and projected state are always `Ready`. Each call overwrites the three output bits.

For each byte, `Spec.try_refine_out` compares those bits with one independent lexical model step starting between tokens. Remaining in a gap without emitting a delimiter means whitespace. A delimiter handoff or entry into comment mode means a delimiter, including `%`. Entering a word means a regular byte. Exploration and refinement must both pass `assert_proved()`. The reported time includes both phases and excludes fault injection.

This covers the entire single-byte domain. It establishes no result about scanning sequences, skipping comments, or interpreting bytes inside strings or streams. Each call must return for the check to complete. Blood cannot prove that an arbitrary implementation call terminates.

## Plain token refinement

The [independent grammar](plain_model_tests.blood) defines the [restricted language](../../docs/specification.md#plain-tokens)
using character sets. Five active states represent gaps, words, names, digits and quoted text. Each admits all 256 bytes and EOF.
The two terminal states each have an idle self-loop, giving 5 × 257 + 2 edges. No cleanup step is needed.
Invariants check boundaries, continuation, string integrity, rejection and closure at EOF. Strong fairness for EOF models a finite source.
A deliberate grammar fault accepts EOF inside a string. The invariant checks EOF in each reachable state,
so just the opening parenthesis reaches the failing state.
The [second traversal](crosscheck_tests.blood) independently checks the five EOF requests and terminal states.

The [refinement](plain_refinement_tests.blood) drives the real `plain_step` and `plain_complete` on this exact graph,
with zero stuttering. Snapshots hold the concrete scanner state and completion flag. EOF success discards the prior mode.
Each mark is an edge result. A deliberate adapter fault treats a space inside a string as a separator.
The checks cover all reachable byte decisions in this subset. They assume each function returns and omit accumulated bytes,
indexes and buffers. Concrete tests and fuzzing check the slice loop. This proof excludes the Wasm wrapper, JavaScript,
operator semantics and unrestricted PDF syntax.

## Scanner refinement

The [second refinement](boundary_tests.blood) calls [`boundary_step`](../../src/boundaries.blood). Its exact graph has **4 states and 772 transitions**. The model offers all 256 bytes and EOF from each of gap, word and comment. One terminal idle loop remains. Each model input and its observation-only `Release` form one edge. The separate lexical proof checks every such release and finite-source liveness.

The scanner's only persistent state is its mode. The snapshot saves that mode and the projection maps `End` to `Done` and the other three modes to their namesakes. There is no buffered input. The adapter overwrites the last output on each input and clears it on idle or restore. `Spec.try_refine_out` checks the successor and both output flags against the independent model before release. No stutter is allowed. Exact exploration and refinement must each pass `assert_proved()`. Time covers both, excluding the deliberate fault.

The proof concerns byte decisions. The [public range API](../../src/boundaries.blood) stops before a word's terminating byte, so a later call can hand off that delimiter or skip the comment. [Direct replays](../fuzz/boundary_tests.blood) check this loop independently of the adapter. Every byte pair is scanned by itself, after `w` and after `%` (196,608 inputs). They check offsets, output order, final position and repeated EOF against the model. VM fuzzing adds inputs of 0–96 bytes biased toward separators. These tests do not prove offset arithmetic or termination for arbitrary lengths. All inputs are outer syntax. [Concrete examples](../specification/boundary_tests.blood) check taking control at a literal opener.

## Number refinement

The [adapter](number_refinement_tests.blood) calls the [real number reader](../../src/number.blood) once on each spelling in the [number model](#numbers). Its stateless graph has **1 state and 9,331 transitions**. Every spelling is legal to offer. A malformed token produces an observed error. Each call overwrites its output and projects back to `Ready`. The snapshot has no buffered input or cursor. Model-only `Release` and `Idle` have no corresponding parser calls. There is no stuttering.

`Spec.try_refine_out` compares the result with one model step. It converts ten-thousandths into the expected normalised pair by repeated division, independently of the reader's byte positions. An adapter fault turns exponent-zero reals into integers. The expected failure on `0000.` checks that the kind matters even at zero.

The domain excludes other byte values, longer spellings and all out-of-range values. [Boundary cases](../specification/number_tests.blood) and [fuzzing](../fuzz/number_tests.blood) exercise those separately. A complete token is supplied by the caller. No scanning, integration with operators or termination of arbitrary implementation calls is proved.

## TJ array refinement

The [adapter](tj_refinement_tests.blood) offers the [real array reader](../../src/tj.blood) all 936 inputs of the [TJ model](#tj-arrays). It serializes the symbols as `(p)`, `<71>`, `-7`, `.5` and `x` followed by spaces. An unrelated leading byte places the opening bracket at offset 1. Completed arrays have an adjacent `TJ`. The decoder supplies only the two known string events. The outer scanner, number reader and array assembly run in Blood.

Each call overwrites the observation and returns to the single stateless `Ready` snapshot. Idle has no parser counterpart. Exact exploration and zero-stutter `try_refine_out` check the returned error or all ordered values, spans, decoded bytes, counts and next cursor. The wrong-cursor control stops on the first closing bracket. The check assumes calls return. It excludes string decoding, arbitrary syntax, larger inputs, scratch contents on error, the browser bridge and instruction semantics.

## Proof rules

For a new or changed model, derive the transitions from the standard independently of parser helpers and fixture answers. State the input alphabet, bounds, resource policies, fairness assumptions, safety invariants and liveness obligations. Distinguish local resource policies from ISO requirements.

[Blood verify v0.0.25](https://github.com/anomalyco/blood/tree/v0.0.25/pkg/verify) is pinned as a test dependency. The [shared driver](proof_tests.blood) builds a single-rooted, exact graph for each model.

1. [Breadth-first exploration](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/verify/space.blood) checks every reachable state and rejects deadlocks. There is no depth cutoff or symmetry folding. The 50,000-state guard is a resource limit. Hitting it before exhaustion fails the check.
2. [Liveness](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/verify/liveness.blood) checks that every admissible run eventually stays in a terminal state. Success and explicit rejection are both terminal. Terminal states have an idle self-loop. A `Release` action discards the previous edge's observation and preserves its result.
3. Require [`assert_proved()`](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/verify/assert.blood) for every positive obligation, including safety and liveness. `Bounded`, `Unknown`, `Sampled` and `Violated` all fail. Review changes to the input alphabet, state count and transition count before updating the [coverage manifest](report.py).
4. Add an intentional fault for the rule under test. Require the expected violation identity and the exact trace or repeating cycle. A timeout, unrelated failure or missing transition cannot satisfy the control.

For lexical boundaries, plain tokens, literals and operators we assume a finite source. Strong fairness on the EOF action means that if input requests recur infinitely often, the source must eventually signal EOF. This rules out an endless supply of new input. An internal loop that never requests input can still violate liveness. Numbers, TJ arrays, progress and streams require no fairness assumption.

## Independent checks

A cleanup action can change the reader to another *valid* state. A state count alone cannot detect this error. The [proof driver](proof_tests.blood) now checks the source and actual destination of every `Release` before merging equivalent states. A refusal or an incorrect result reaches a dedicated failure state. Each model states which fields must survive and which observations must clear.

The [second traversal](crosscheck_tests.blood) calls the same models directly without using the verification library’s graph or liveness algorithms. It reconstructs the graphs, checks 14,928 releases and writes the edges under `.reports/verification/graphs/`. The [Python check](crosscheck.py) verifies that every state has a successor and every terminal state remains terminal. It checks that every fair EOF forces termination. Any infinite fair run that avoids termination must then eventually avoid all EOF-enabled states. The remaining nonterminal graph must be acyclic. A deliberately broken recovery loop must fail this check on the repeating Skip action.

Both traversals share the model definitions. Neither establishes that all PDF rules have been modelled. `make verify-library` separately runs the 299 self-tests in the locked Blood library. A missing package, a change in test count or a skipped test fails the check.

## What the models cover

### Lexical boundaries

All 256 byte values and EOF are offered in each of gap, regular run and comment modes. The transition uses a byte table. The invariants independently classify numeric values. They check that the six whitespace bytes separate tokens, regular runs end exactly at a boundary or EOF, and the nine non-comment delimiters are handed off once. A percent sign starts a comment, which suppresses all output until CR, LF or EOF. CRLF leaves the reader in a gap.

The model forgets spelling and length. It treats delimiter handoff as atomic. It does not assemble names, numbers, paired delimiters or nested objects.

### Numbers

An atomic `Read` offers every string of zero through five bytes drawn from `0`, `2`, `+`, `-`, `.` and `x`. This gives 9,331 choices, including empty input and malformed suffixes. Two digits exercise zero and nonzero place values. The model splits around a period, interprets the digit strings separately and records rejection, an integer or an exact number of ten-thousandths. At most four digits follow the point. A separate right-to-left invariant checks sign, digit count, punctuation, kind and positional value.

`Release` must discard the spelling and preserve the result. All paths reach a terminal idle loop after two actions. The graph contains one root, one observation per spelling and 115 distinct terminal results. There is no EOF or fairness assumption. This bound applies only to exploration.

### Literal strings

The initial state follows the opening parenthesis. Depths one through three are represented. A fourth level returns a resource error. Three is a model policy, not an ISO nesting limit. The alphabet contains both parentheses, backslash, all five named escape letters, CR, LF, octal digits 0–7 and ordinary byte X. Other ordinary bytes are represented by X. This abstraction does not establish equivalence for every omitted byte.

The model checks the depth change and zero, one or two output bytes of each step. It handles escaped parentheses, escaped backslash, unknown escapes, normalized line endings, continued lines, one to three octal digits and discarded high bits. The first non-octal character after a short escape must still be processed. Only an unescaped outer close succeeds. EOF while open rejects, including after a backslash. The model retains no accumulated string. Use concrete long, binary and deeply nested inputs for memory, encoding and stack behaviour.

### TJ arrays

One atomic offer contains zero through three symbols drawn from two distinct decoded strings, a negative integer, a positive decimal and an invalid object. The source either closes or ends early. Three local (element, byte) budgets are (3, 3), (2, 3) and (3, 1). The root has (1 + 5 + 25 + 125) × 2 × 3 = 936 actions. Each reaches a terminal observation with an idle loop. No fairness assumption is needed.

The model collects bytes, integers and tenths. Its independent invariant checks each input position against the capacities and type rule, then requires closure and compares output cardinality, order, kind and value. Running out of slots precedes inspecting the next object. The bounds describe the proof domain only. [Boundary cases](../specification/tj_tests.blood) and [generated arrays](../fuzz/tj_tests.blood) exercise additional limits and trivia.

### Operators

Inputs are already separated into name, number, byte string, valid text array, two-byte keyword or EOF. The alphabet includes `BT`, `ET`, `Tf`, `Td`, `Tj`, `TJ`, `tj` and `??`. There are two operand slots, one text-object bit and one font-selected bit. The signature checks independently match raw keyword codes against operand shapes. They cover order, cardinality, type, complete consumption, rejection without partial effects and clean EOF.

This fragment starts outside a text object without a font. It permits `Tf` outside text objects and carries font selection across them. It rejects nested text objects, showing text without a selected font, excess operands, and unknown keywords outside compatibility sections. Other operators, `BX`/`EX`, font resource lookup, graphics-state restoration and array internals are outside this model. Exercise them with focused examples and differential tests.

### Progress

The reader starts with capacity for four bytes. EOF can arrive at any scan point, covering lengths zero through four. A scan may consume a byte directly or use lookahead and dispatch. Invalid input can be skipped or rejected. The initial capacity is conserved between used and unused slots. No pending read may occur with zero remaining capacity. Exhaustion or an explicit rejection must eventually settle the reader, even under adversarial choices.

This is a control-flow policy for future parser code. It cannot prove that a concrete loop returns from a single call. Use timeouts, truncation tests and fuzzing for actual loops, recursion, reference cycles and large inputs.

### Stream boundaries

The dictionary and indirect length are assumed resolved. Encoded length and decoded budget each range independently from zero through three. After `stream`, LF or CRLF is required. A lone CR is invalid. Each payload read advances one encoded byte and produces zero, one, two or four decoded bytes. A final flush uses the same choices. Early EOF, missing keywords and extra separators reject. At most one optional EOL precedes the atomic `endstream` token.

The model checks exact encoded extent, no reads beyond it, preservation of counters on rejection and the decoded cap before releasing any burst. The cap is a local resource policy. Arbitrary bursts include combinations real filters may never produce. This proves neither DEFLATE correctness nor handling of large integer arithmetic, fragmented markers or document-wide budgets. Use independent compressed fixtures, boundary-value tests and fuzzing for those.

## Counterexamples

The tests preserve the complete witness as typed actions. The shorter descriptions below omit `Release` bookkeeping.

| Fault | Reproducing input or execution | Expected violation |
| --- | --- | --- |
| Classifier adapter treats `%` as regular | byte 37 | `classify` / `conform.output` |
| Plain model accepts EOF in an unfinished string | opening parenthesis | `closed-at-eof` |
| Plain reader splits a space inside a string | opening parenthesis, space | `mark` / `conform.output` |
| Scanner adapter loses a word before `%` | bytes 1, 37 | `scan` / `conform.output` |
| Number model accepts a numeric prefix before `x` | `Read("0000x")` | `complete-number` |
| Cleanup changes real zero to integer zero | `Read("0000.")`, release | `release-preserves-state` |
| Reader adapter collapses a real into an integer | `Read("0000.")` | `read-number` / `conform.output` |
| TJ model drops an adjustment | closed literal, literal, negative integer with both budgets 3 | `tj-count` |
| TJ adapter excludes the closing bracket | closed empty array with both budgets 3 | `read-tj` / `conform.output` |
| Comment ends on space | percent, space | `ignore-comment-body` |
| Cleanup resumes a comment | percent, CR, release | `release-preserves-state` |
| Remove the finite-source assumption | repeat NUL and release from the root | liveness, a repeating cycle |
| Cleanup retains the last literal byte | open parenthesis, release | `release-preserves-state` |
| Cleanup loses the selected font | name, number, `Tf`, `BT`, `ET`, release | `release-preserves-state` |
| Cleanup resets the decoded count | length 0, cap 1, LF, flush 1, release | `release-preserves-state` |
| Escaped close ends a string | backslash, right parenthesis | `escaped-depth` |
| Font operand leaks | name, number, `Tf` | `consume-all` |
| Last invalid byte retried forever | three consumed bytes, invalid byte, then repeat skip | liveness, a repeating cycle |
| Optional EOL counted as payload | length 0, cap 0, LF, flush 0, optional EOL | `encoded-boundary` |
| One extra output byte allowed | length 1, cap 0, LF, read producing 1 | `output-cap` |

For each of the 256 bytes the adapter flips every nonempty subset of the three result bits. All 1,792 incorrect outputs must cause `classify` / `conform.output` on the affected byte. The named percent fault is one of these cases. A separate 100-state lexical walk must stop at the state limit and the liveness check must reject that incomplete graph.

On a new failure, keep the action list, model revision and failure identity. For a liveness failure keep both the path into the cycle and the cycle. Rerun that model by name. Exhaustive graph witnesses are deterministic paths, distinct from the replay tokens for randomized Tape tests.

## Adding implementation proofs

When the corresponding Blood parser component exists, add a **separate** test for its real state transitions.

1. Implement [`verify.Sut`, `verify.Snapshot` and `verify.Named`](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/verify/conform.blood). Start at the same single root. Preserve all concrete state needed to resume, including buffered input. Project concrete state to the documented abstraction.
2. Run the real component on the offered actions. Keep the most recent output separate from snapshot identity and overwrite it on every accepted action. Map observation-only steps explicitly. Modelled error states are observable outcomes. Reserve `Refused` for genuinely illegal actions.
3. Use `Spec.try_refine_out` with an exhausted exact graph and assert the result with `assert_proved()`. Check each output and the projected successor. Start with zero stutter. Justify any extra retries. Include a deliberately incorrect adapter and require its specific output or state violation.
4. Report the input domain, projection, assumptions, concrete coverage and any nonterminating call risks separately. The library caps concrete realizations at 64 per abstract state and `max(16 × states, 4096)` overall. A budget failure is inconclusive. Split the domain or improve the abstraction and retain concrete tests.

Finite exploration does not establish an unbounded theorem about arbitrary file sizes or recursive structures. A general result would need a separate inductive proof. No model here imports or simulates a future parser as a substitute for refinement.
