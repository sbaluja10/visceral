# Formal verification

**42 finite models have safety and liveness proofs.** The implementation checks cover byte classification,
outer scanning, plain and content tokens, operand grouping, literal transitions, numbers, names,
hexadecimal strings, `TJ` arrays, line dashes, text and graphics instructions, paths, device colours, colour spaces, marked content,
streams, ASCII85, filter chains, PNG prediction,
objects, compressed members and indexed lookup, cross-reference tables and streams, revision loading, catalog dictionaries,
page traversal and selection, font resolution, named XObjects, form invocation, ToUnicode lookup, text run assembly, WinAnsi, Unicode extraction and page text.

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
# Check dash arrays and phases through the decoded pipeline
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k 'dash patterns'
# Check the number model and actual reader on the same short spellings
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k numbers
# Check the section model and supplied-offset reader
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k xref
# Check the name model and reader across three output capacities
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k names
# Check hexadecimal syntax, output, errors and guards
BLOOD_NO_VERDICT_CACHE=1 blood --frozen test --tag verification --engine native --show-output -k 'hex strings'
```

The [runner](report.py) disables the verdict cache. It writes measurements to `.reports/verification/models.json` and the full output to `.reports/verification/witnesses.log`. GitHub Actions publishes both as **verification-report** for 30 days, including the log if an obligation fails. Per-model time measures safety exploration and liveness together using the monotonic clock. The command time also includes compilation, startup, negative controls and the independent traversal.

| Model | ISO 32000-1 clauses | Reachable states | Transitions | Implementation refinement |
| --- | --- | ---: | ---: | --- |
| [Lexical boundaries](lexical_tests.blood) | 7.2.2–3 | 775 | 1,543 | [Byte classes](#byte-classification-refinement) and [scanner step](#scanner-refinement) |
| [Plain tokens](plain_model_tests.blood) | 7.2.2, 7.3.3–5 | 7 | 1,287 | [Byte transition and EOF](#plain-token-refinement) |
| [Content tokens](content_model_tests.blood) | 7.2–3, 7.8.2 | 1,168 | 1,638 | [Dispatch through handoff](#content-token-refinement) |
| [Operand grouping](pipeline_model_tests.blood) | 7.8.2 | 1,995 | 2,775 | [Ordered groups and EOF](#pipeline-refinement) |
| [Pipeline profiles](profile_model_tests.blood) | 7.8.2, 8.4, 9.4 | 241 | 480 | [Decoded numeric instructions](#pipeline-profiles) |
| [Dash patterns](dash_model_tests.blood) | 8.2, 8.4.3.6, 8.4.4 | 2,041 | 4,080 | [Both decoded profiles](#dash-refinement) |
| [Numbers](number_tests.blood) | 7.3.3 | 9,447 | 18,777 | [Short tokens](#number-refinement) |
| [Names](name_tests.blood) | 7.3.5 | 14,916 | 28,958 | [Short names](#name-refinement) |
| [Literal strings](literal_tests.blood) | 7.3.4.2 | 4,730 | 9,005 | [Bounded step](#literal-refinement) |
| [Hexadecimal strings](hex_string_tests.blood) | 7.3.4.3 | 11,369 | 22,680 | [Bounded calls](#hexadecimal-string-refinement) |
| [Objects](object_model_tests.blood) | 7.3.6–7, 7.3.9–10, 7.5.4 | 217 | 432 | [Complete reads](#object-refinement) |
| [Operators](operator_tests.blood) | 7.8.2, 9.3.1, 9.4.1–3 | 1,176 | 2,184 | [Instruction refinement](#instruction-refinement) |
| [Compatibility sections](compatibility_model_tests.blood) | 7.8.2 | 133 | 727 | [Decoded groups](#compatibility-refinement) |
| [Marked content](marked_model_tests.blood) | 14.6, 14.9.4 | 19 | 100 | [Marked content refinement](#marked-content-refinement) |
| [Graphics](graphics_model_tests.blood) | 7.8.2, 8.2, 8.4, 8.6.8, 8.7.4.2, 9.3–4 | 1,290 | 13,886 | [Graphics refinement](#graphics-refinement) |
| [Paths](path_model_tests.blood) | 8.2, 8.5, 8.6.8 and local recovery | 1,782 | 27,361 | [Path refinement](#path-refinement) |
| [Colour spaces](colour_space_model_tests.blood) | 8.4.2, 8.6.8 | 2,625 | 40,375 | [Typed selections and colour settings](#colour-space-refinement) |
| [Progress](progress_tests.blood) | 7.2, 7.8.2 and local recovery policy | 22 | 38 | Pending |
| [Streams](stream_tests.blood) | 7.3.8.1–2, 7.4 and local budget policy | 942 | 1,548 | [Bounded calls](#stream-refinement) |
| [Filter chains](filter_chain_model_tests.blood) | 7.3.8, 7.4.1 and local budget policy | 271 | 540 | [Ordered decoding](#filter-chain-refinement) |
| [PNG prediction](png_model_tests.blood) | 7.4.4.4 and local budget policy | 769 | 1,536 | [Two tagged rows](#png-refinement) |
| [TJ arrays](tj_model_tests.blood) | 7.3.6, 9.4.3 | 937 | 1,872 | [Assembly with supplied strings](#tj-array-refinement) |
| [ASCII85](ascii85_tests.blood) | 7.4.3 and local budget policy | 2,634 | 5,058 | [Group refinement](#ascii85-refinement) |
| [ToUnicode](tounicode_tests.blood) | 9.7.6.2, 9.10.2–3 | 2,441 | 4,852 | [Read and look up](#tounicode-refinement) |
| [Resolver](resolver_tests.blood) | 7.3.9–10, 7.5.4 and local byte window | 491 | 970 | [Numeric objects](#resolver-refinement) |
| [Object streams](object_stream_model_tests.blood) | 7.5.7–8 | 961 | 1,920 | [Type 2 selections](#object-stream-refinement) |
| [Cross-reference streams](xref_stream_model_tests.blood) | 7.5.4–5, 7.5.8 and compact head compatibility | 833 | 1,664 | [Typed rows](#cross-reference-stream-refinement) |
| [Page text](page_text_model_tests.blood) | 7.3.5, 7.3.9–10, 7.8.3, 8.4.5, 8.7.4.2, 8.9.2, 8.9.7, 9.3.6, 9.6, 9.7.3–6, 9.8.1–2, 9.9, 9.10.2–3, 14.6.2–3, 14.8.2.3.3, 14.9.4 and local scalar cap | 2,634 | 5,266 | [Whole page calls](#page-text-refinement) |
| [File reader](reader_model_tests.blood) | 7.3.7–10, 7.4.4, 7.7.3, 7.8.2 and local policies | 337 | 672 | [Page selection](#file-reader-refinement) |
| [Flate LF before EOL](flate_lf_model_tests.blood) | 7.3.8, 7.4.4 and local producer exception | 673 | 1,344 | [Framed page reads](#flate-lf-refinement) |
| [Catalog objects](page_objects_model_tests.blood) | 7.7.2–3 | 145 | 288 | [Parsed page dictionaries](#catalog-refinement) |
| [Page trees](page_tree_model_tests.blood) | 7.7.2–3 | 257 | 512 | [Page occurrences](#page-tree-refinement) |
| [Classic cross-reference sections](xref_model_tests.blood) | 7.2.2–3, 7.5.4–5 | 1,801 | 3,600 | [One-row sections](#cross-reference-refinement) |
| [Text runs](run_model_tests.blood) | 8.4, 9.3–4, 9.6, 9.7.5.2 and local piece policy | 325 | 648 | [Font restoration and shows](#text-run-refinement) |
| [Extraction](extraction_model_tests.blood) | 9.4.3, 9.10.2 and local budget policy | 406 | 810 | [Two-piece calls](#extraction-refinement) |
| [Documents](document_model_tests.blood) | 7.5.2–6, 7.5.8, F.3 | 2,151 | 4,300 | [Classic updates and stream sections](#document-refinement) |
| [Compressed lookup](packed_model_tests.blood) | 7.5.6–8 | 121 | 240 | [120 complete calls](#compressed-lookup-refinement) |
| [Indexed streams](loader_model_tests.blood) | 7.3.8–10, 7.5.4 | 161 | 320 | [Typed lookups](#indexed-stream-refinement) |
| [WinAnsi](winansi_model_tests.blood) | 9.10.2 and D.2 | 257 | 512 | [Single codes](#winansi-refinement) |
| [Page fonts](font_model_tests.blood) | 7.3.8, 7.4.4, 7.8.3, 9.6, 9.10.2–3 and local compatibility options | 385 | 768 | [Two selections](#page-font-refinement) |
| [Named XObjects](xobject_model_tests.blood) | 7.8.3, 8.8–10 | 85 | 168 | [Resource lookup](#named-xobject-refinement) |
| [Form invocation](invocation_model_tests.blood) | 7.8.3, 8.8–10, 9.3.6, 14.6.3 | 75 | 148 | [Page execution](#form-invocation-refinement) |
| **Model totals** | | **74,045** | **215,882** | |

These are 42 separate proofs. The totals include observation and terminal steps. They do not measure PDF coverage, test-case counts, or the states of a combined parser.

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

## Literal refinement

The [adapter](literal_refinement_tests.blood) starts immediately after the opener and calls the
[real step](../../src/literal.blood) with the [model’s](#literal-strings) depth limit of three.
The graph has **230 states and 4,505 transitions**. At each of three depths, the reader can be in the
body, after backslash, after CR, or holding one of 8 single-digit or 64 two-digit octal prefixes.
Each of those 225 states admits 19 bytes and EOF. The five terminal states (closed, too deep and
unfinished at three depths) each have one idle edge.

A snapshot stores the entire concrete state, including the octal prefix or pending LF decision.
Projection retains depth and maps the mode and pending digits to the model. Each byte or EOF edge
includes the model’s observation-only `Release`. `try_refine_out` compares both output positions in order
and the successor with zero stutter. Idle clears output without calling the parser. Input after a terminal
state and idle before termination are disabled. A deliberate fault repeats LF after CR.

The proof assumes calls return. It covers the reduced alphabet and bounded counter, excluding the
opener check, source indexes, buffers and Wasm. The whole-slice reader uses the full `u64` range.
[Concrete tests](../specification/literal_tests.blood) include 4,096 levels, all 512 three-digit
octal values and every split of a mixed string. [VM fuzzing](../fuzz/literal_tests.blood) constructs
balanced strings with known values and varies truncation and output capacity.

## Content token refinement

The [model](content_model_tests.blood) loads one finite ASCII input. It offers every length from zero through
two over 21 symbols (space, CR, all ten delimiters, `+ - . 2 x B I D E`) and eight longer inputs for reserved
words, comments and adjacency. That gives 471 streams. Each Next must advance over a nonempty token,
stop with the old cursor on rejection or reader handoff, or reach the end on EOF. The dictionary invariant
requires two consecutive left angle brackets to form one opening token. Terminal states idle forever.
Finite lengths need no fairness assumption. The model uses the independent number grammar for word values.

The [adapter](content_refinement_tests.blood) runs the real tokenizer with `Pending {}` and empty scratch
on the same graph. Load and Idle are bookkeeping. Each Next compares the complete token or typed failure
and the successor including the absolute cursor, source and stop state. Snapshots preserve these fields,
clear the last observation on restore and permit no stutter. Both exact graphs have 1,168 states and 1,638 edges.
The proof assumes each call returns. Reader decoding, longer arbitrary inputs, range extremes and buffer
writes are outside this bound. See the [separate integration and concrete cases](../../docs/specification.md#content-tokens)
and [fuzz tests](../fuzz/content_tests.blood).

## Pipeline refinement

The [model](pipeline_model_tests.blood) loads zero through four cells from `7 `, `0 `, `q `,
`%\r` (actual CR) and `] `. These 781 sources exercise operand order, word boundaries,
comments, two operand slots, a third operand, invalid objects and dangling operands.
The two slots are a local policy. Safety checks exact operand positions, bounded progress on
a word and trivia-only EOF. Each next call advances through a word or stops. Terminal states
idle. Finite sources need no fairness assumption.

The [adapter](pipeline_refinement_tests.blood) snapshots the source, cursor and stop state,
clears observations on restore and calls the real `next_group` with empty scratch and a
two-operand limit. Each Next compares all numbers and spans, EOF or error and the
projected successor with zero stutter. Load and Idle provide bookkeeping. Both exact graphs have
1,995 states and 2,775 transitions. Each call is assumed to return. The alphabet excludes byte
objects, array internals and arbitrary word spellings. Operator semantics, allocation, streams
and filter decoding are outside this proof. The [integration cases](../../docs/specification.md#reproducing-the-pipeline-checks)
check those handoffs separately.

## Pipeline profiles

The [model](profile_model_tests.blood) offers one complete source per call. Cross both profiles
with bare, saved (`q`) and text (`BT`) contexts, zero to seven consecutive integers starting at 1,
and `cm`, `Tm`, `Td`, `XX` or EOF. Each word is followed by the matching `Q` or `ET` when applicable.
EOF leaves the context open. The two- and six-operand limits are local policies. Safety checks
first-word rejection, the first excess operand and exactly which complete instructions succeed.
Every call reaches a terminal idle loop without fairness.

The [adapter](profile_refinement_tests.blood) constructs the bytes with spaces and a final `%ok`
comment, then calls `decoded_with_profile` with empty scratch. It snapshots readiness or the completed
call and clears observations on restore. Each edge compares the returned instructions, integer values
and all ranges or the precise error and offset. Both graphs exhaust 241 states and 480 transitions
(240 calls and 240 idle loops) with zero stutter. Calls are assumed to return. The proof excludes
arbitrary syntax, nested saves, byte objects, arrays and rendering. [Mixed streams](../specification/extended_pipeline_tests.blood)
and [generated cases](../fuzz/extended_pipeline_tests.blood) exercise the wider parser domain.

## Dash refinement

The [model](dash_model_tests.blood) offers every array of zero through three items over zero,
one half, a negative integer and a string. Cross the 85 arrays with those four phases, bare,
saved and text contexts, and both profiles. Each call reaches a terminal idle loop without
fairness. Safety checks that only Extended accepts `d`, that the phase is numeric and that
every nonempty accepted array contains a positive value and only nonnegative numbers.
Allowing all-zero arrays fails `dash-values` on a single zero length with zero phase.

The [adapter](dash_refinement_tests.blood) spells the values `+0`, `.5`, `-2`, `()` and calls
`decoded_with_profile` with empty scratch. Snapshots retain readiness or the request and outcome.
Every call compares the exact error and word span or every emitted instruction, value and range,
including `q Q` and `BT ET` when present. Both graphs exhaust 2,041 states and 4,080 transitions
with zero stutter. Changing a negative phase to positive fails the output check on `[]-2 d`.
Calls are assumed to return. This excludes rendering, arbitrary numbers and larger arrays.
[Generated calls](../fuzz/dash_tests.blood) also vary length, comments and truncation.

## Number refinement

The [adapter](number_refinement_tests.blood) calls the [real number reader](../../src/number.blood) once on each spelling in the [number model](#numbers). Its stateless graph has **1 state and 9,331 transitions**. Every spelling is legal to offer. A malformed token produces an observed error. Each call overwrites its output and projects back to `Ready`. The snapshot has no buffered input or cursor. Model-only `Release` and `Idle` have no corresponding parser calls. There is no stuttering.

`Spec.try_refine_out` compares the result with one model step. It converts ten-thousandths into the expected normalised pair by repeated division, independently of the reader's byte positions. An adapter fault turns exponent-zero reals into integers. The expected failure on `0000.` checks that the kind matters even at zero.

The domain excludes other byte values, longer spellings and all out-of-range values. [Boundary cases](../specification/number_tests.blood) and [fuzzing](../fuzz/number_tests.blood) exercise those separately. A complete token is supplied by the caller. No scanning, integration with operators or termination of arbitrary implementation calls is proved.

## Stream refinement

The [adapter](stream_refinement_tests.blood) checks the [whole call](../../src/streams.blood) on **1 state and 576 transitions**.
Each offer combines three headers (LF, CRLF, lone CR), six endings (direct, LF, CR, CRLF, two LFs, joined keyword),
four budgets (0–3) and eight bodies. Four are prefixes of `25 00 0a`. The other four are Python zlib encodings of zero, one, two or four X bytes.
Every call is legal to offer. A fresh result replaces the last observation. No input or cursor persists across calls.
The snapshot and successor are always Ready, with zero stutter.

Each expected result replays [the stream model](stream_tests.blood) through the terminal action.
Unfiltered bytes produce one byte each. A compressed member maps to one opaque encoded unit with all output charged at flush.
This tests the final cap without assuming the decoder's internal emission schedule. Release has no public effect.
The check compares typed rejection (framing takes priority), all decoded bytes, both concrete range endpoints and the next cursor.
An adapter granting an extra byte to Flate fails on a single X at budget zero.

The general model uses arbitrary bursts. The refinement covers only these complete calls and assumes they terminate.
It proves no property of DEFLATE internals, arbitrary lengths or Wasm. [Exhaustive substitutions](../fuzz/exhaustive.py),
[binary fuzzing](../fuzz/stream_tests.blood) and [boundary cases](../specification/stream_tests.blood) exercise those byte and length limits separately.

## Filter chain refinement

The [model](filter_chain_model_tests.blood) offers nine Table 5 declarations against three filter
limits (0–2), five intermediate limits (0, 3, 4, 8, 9) and two final limits (0, 1).
A call carries an opaque one-byte payload. The declarations cover absent and empty filters, single ASCII85
or Flate, both two-stage orders, an unknown name, a short parameter array and unsupported TIFF predictor 2.
The intermediate size is the encoded length of the inner stage, nine bytes for Flate or four for ASCII85.
Count rejection precedes declaration checks, then intermediate and final limits apply in order.
These are local policies. Each call reaches a terminal state that only idles. No fairness is required.

The [adapter](filter_chain_refinement_tests.blood) reads each dictionary, looks up both entries and
calls the [real filters](../../src/filters.blood) with fixed Python encodings of X. It compares the entire
payload or the specific error on all 270 offers. A call retains no cursor or scratch data. Both the snapshot
and successor are Ready, with zero stutter. Results are replaced on each call.
This assumes each call terminates and covers neither arbitrary metadata nor codec internals.
[Longer chains and binary inputs](../../docs/specification.md#filter-chains) have separate differential tests.

### Indirect content filter checks

The filter model begins with resolved metadata. Indexed resolution and decoding
have separate models. Their composition for arbitrary files remains outside
those proofs. The [reader checks](../specification/indirect_filter_tests.blood)
enumerate 80 combinations of the opt-in flag, singleton versus array, two
stage limits and ten cumulative output budgets with a repeated stream.
Each ASCII85 zero group contributes four bytes. The expected result depends
only on the flag and budgets. Other cases exercise stale and missing references,
cycles, nulls, invalid shapes, parameters, Flate and exact source spans.
A separate table checks indirect nulls, aliases, stale and absent parameter
references with direct and indirect filters at exact and one-short hop limits.
[Generated checks](../fuzz/indirect_filter_tests.blood) compare the direct
and indirect results with varied payloads and limits.

## PNG refinement

The [model](png_model_tests.blood) offers two rows of two one-byte pixels. The first row uses None.
Its bytes and the next row's first delta each range over 0, 85, 170 and 255. The last delta is 1.
The second selector ranges from 0 through 5. At a local cap of three bytes, inflation fails before
row checks. At four, selector 5 fails and the other five produce four bytes. The model checks the
first row, neighbor relationships, rejection and limits. It chooses Paeth by minimizing squared
distance in priority order. Each call terminates in an idle loop without fairness assumptions.

The [adapter](png_refinement_tests.blood) compresses each offer, parses a `/Predictor 10`
dictionary and calls the real filter chain. It compares every byte or the precise error for
6 × 4³ × 2 = 768 offers. Each call replaces the observation and returns to the single Ready
snapshot with zero stutter. The proof assumes calls return. It excludes arbitrary compressed
streams, dimensions and component widths. [Differential tests](../../docs/specification.md#png-prediction)
check those geometries separately.

At cap 4, ignoring the upper neighbor breaks Up on rows `00 00 55 02 00 01`.
Forcing the second selector to None in the adapter breaks Sub on `00 00 00 01 55 01`.
Both controls require that exact first failing call.

## Object refinement

The [adapter](object_refinement_tests.blood) spells every model action as bytes with a prefix, a comment
between numbers and a closing delimiter or truncation. It calls the [object reader](../../src/objects.blood)
with fresh buffers at offset 1 and compares rejection with unchanged cursor or the consumed extent,
decoded keys, null lookup, array location and typed pair or reference. Rejection reasons are abstracted.
The snapshot and projection are `Ready`. No input persists between calls. The output is overwritten on
every call. There is no stuttering or model idle action in the one-state, 216-edge call graph.

This checks the specified dictionary shape, assuming calls return. It excludes arbitrary nesting, string
decoding, memory limits and general byte coverage. [Concrete tests](../specification/object_tests.blood)
exercise depth, capacity, aliases and malformed handoffs. The 4,095-entry boundary runs under the
native verification tag separately from the graph counts.

## Instruction refinement

The [adapter](instruction_refinement_tests.blood) calls the [assembler](../../src/instructions.blood)
in the original `TextOnly` profile on all actions of the [operator model](#operators). Each nonterminal step includes its observation-only
`Release`. A terminal step discards the observation and retains success or failure and the final pending
state. The exact graph has **170 states and 1,178 transitions**. Each of 84 active states offers
four operand types, eight spellings and EOF. The 84 rejected and two completed states each have one idle loop.

Snapshots preserve the actual operands including spans, both flags and the caller's terminal status.
`Spec.try_refine_out` checks the projected categories, flags and status with zero stuttering.
The separate output check compares the exact remaining slots and emitted instruction, including
source ranges and order. Rejections emit nothing. A mutant swaps two emitted operands.

The proof uses fixed, distinct two-byte ranges per kind and slot, including a third slot to test
overflow. It checks a step at a time and assumes each call returns. Other offsets, other spellings,
invalid ranges and complete streams are exercised separately. It assumes already typed operands
and proves nothing about tokenization, array contents, error subtypes, Wasm or JavaScript.

## Compatibility refinement

The [model](compatibility_model_tests.blood) assumes a selected font and a finite
source with strong fairness on EOF. Each of 33 depths and two text scopes offers
ten actions. They cover both markers, each with and without an illegal operand,
an unknown extension, unsupported `MP`, `BT`, `ET`, a show and EOF.
Safety checks balance, the local depth limit of 32, strict dispatch and closure.
Each active state has a matching rejection state. One additional state accepts
EOF. The 67 terminal states idle, giving 133 states and 727 transitions in all.

The [adapter](compatibility_refinement_tests.blood) calls `next_instruction` on
one complete group or a comment at EOF, resetting the fragment offset for each
call. It retains the instruction state and termination status. It checks the
cursor, exact errors or emitted words and operand bytes, and all instruction
fields against the projected successor with zero stutter. Calls are assumed to
return. The model excludes other graphics, arbitrary operands, fonts and form
execution. The [page tests](../specification/compatibility_tests.blood) cover
cross-group extraction, paths, form isolation and tagged replacement text.

## Marked content refinement

The [model](marked_model_tests.blood) counts marks outside and inside a text object separately.
Its local cap of two admits three states outside text and six inside. Each offers `MP`, `BMC`, named or
inline `BDC`, `EMC`, `BT`, `ET`, a string tag, an unknown word and EOF. Each rejection preserves
both counts. Nine failed states and one successful terminal state loop on idle. The model checks
balanced EOF, inverse push/pop, nesting and the cap. Strongly fair EOF forces termination.
Accepting EOF with an open mark violates `marked-eof` after `Plain`.

The [adapter](marked_refinement_tests.blood) calls the actual reader once per complete fragment from
offset zero, retaining the full parser state between calls. It projects depth and the depth at `BT`
to the two counts. It checks cursor, exact events, bytes, ranges, errors and instruction state with
zero stutter across **19 states and 100 transitions**. The point controls detect an incorrect push or omitted event. Dropping the first inline event gives
`ConformOutput` after `Inline`. Calls are assumed to return. The proof excludes arbitrary spellings,
cross-fragment offsets, other instructions and larger budgets. Concrete tests exercise those cases.

The [combined tests](../specification/marked_graphics_tests.blood) separately check all 63 pairs
of three unfinished path states and 21 interruptions (five mark forms, `gs`, `d`, `Do`, `sh`, six device
words and six colour space words). They require the exact error offset and unchanged cursor and state. The graphs for marked content,
paths and graphics remain separate. Their totals do not include this cross-check.

## Graphics refinement

The [additional model](graphics_model_tests.blood) and [adapter](graphics_refinement_tests.blood)
share an exact graph of **1,290 states and 13,886 transitions**. The 644 active states combine two
text scopes, 14 reachable saved/current font configurations and 23 pending shapes. These are
zero through six numbers, a name or string followed by zero through five numbers, or two numbers
and a string followed by zero through three numbers. Even a prefix with no matching operator
can buffer a number until the sixth slot is full.
Every active state offers a number (including overflow), `Q BT ET Tf gs sh cm Tm TD T* ' " g G rg RG k K` and EOF.
Offer `q` below depth two, a name on empty, and a string on empty or two numbers. All 644 failures
and both clean completions idle forever. Strong EOF fairness expresses finite input. No Release
or stuttering is needed. Invariants check matrix shape and scope, font restoration, clean EOF,
operand consumption, showing text and atomic rejection. With no resource lookup, `gs` consumes
one name in either scope and clears the current known-font flag. Together with `Tf`, this
allows every combination of saved and current flags through two saves. The model fault that
keeps the font violates `external-font` after Name, Number, Font, Name when checking the next
`gs` transition. The adapter that drops its output fails on Name, External.
At each of the 644 active states the model also offers `sh`. One name outside
text consumes the prefix and preserves the current and saved font flags.
The adapter checks the emitted name and word spans or the precise `Operands`
or `TextScope` error. Unfinished paths have separate concrete checks.
Device colours require one, three or four numbers in either scope. Success clears the pending
operands and selects the indicated fill or stroke space.

Each edge calls the default assembler or checks EOF, except terminal idle. A fixed token bank
provides disjoint, ordered ranges within each instruction. A separate digit follows the sixth
slot for overflow checks. Any `InvalidSpan` fails the output check, including on rejection. As in the original
refinement the caller supplies a new token per step, without modelling inter-instruction offsets.
The adapter observes both colour channels after each step, then resets them to DeviceGray
before saving the assembler and terminal status. No word in this alphabet consults a prior
colour space to validate operands or emit tokens. The output check compares the selected
channel against the action and requires all saved colour slots to remain at their defaults.
The [colour space refinement](#colour-space-refinement) carries both channels through `q` and `Q`.
The [combined tests](../specification/colour_space_pipeline_tests.blood) check persistence across
device and generic words in 300 cases (25 starting pairs, six device words and both scopes).
Projection reads the scope, font, saved frames, operand shape and status. The separate output
check compares exact pending and emitted tokens and rejects stray state bits.
A model fault keeps the current font on restore.
One adapter fault exchanges the two translation operands of a six-number instruction.
Another repeats the sixth digit span instead of offering the seventh. The first four numeric
slots contain `1 0 1 0`. A model fault accepts `k` after three numbers. An adapter fault
exchanges the yellow and black spans. A further fault reports an RGB stroke for an RGB fill.

The proof assumes returning calls. It excludes a third save, numeric value restrictions, clipping,
other pending shapes, other words, error distinctions beyond `InvalidSpan` for words other than `sh`, resource resolution
and rendering. The [concrete tests](../specification/extended_instruction_tests.blood)
and [generated cases](../fuzz/graphics_tests.blood) cover those input boundaries and the 32-frame limit.
[Colour tests](../specification/device_colour_tests.blood) check exact decimal endpoints and rejection
in every slot. [Generated thousandths](../fuzz/device_colour_tests.blood) vary sign and padding.
The independent traversal checks all 644 EOF requests. The original two-slot graph and witnesses
remain separate.

## Colour space refinement

The [model](colour_space_model_tests.blood) starts with DeviceGray on both channels.
Each channel can select DeviceGray, DeviceRGB, DeviceCMYK, Pattern or an opaque resource.
The 1,300 active states combine 25 current pairs, 26 saved configurations (empty or one pair)
and two text scopes. Each offers both channels' five selections and eight colour settings,
`Q`, `BT`, `ET` and EOF. Offer `q` only without a saved frame. The setting alphabet includes
one to four numbers for `sc` or `SC`, a value above one, two or three numbers for `scn`
or `SCN`, and a single pattern name for those same N forms. Rejection preserves the pair
and scope. Successful EOF requires balanced scopes. The 1,300 failures and 25 completions
idle forever. Strong EOF fairness models a finite source. Independent traversal checks
all 1,300 EOF requests.

Each [adapter](colour_space_refinement_tests.blood) edge feeds one instruction's typed
operands and word to the real assembler, checks EOF or idles. The snapshot retains all
concrete slots, spaces and stack entries. Projection reads both channels, the saved pair,
text scope and completion status. The zero-stutter output check compares exact words,
ordered spans, pending operands on rejection and error kinds. Unused frames must be clear.
Across the 25 current pairs, 112 different combinations of pair and nonempty rejected
operand prefix each have 52 saved-frame and text configurations. Their extra terminal
states and idle loops give **8,449 states and 46,199 transitions** in the refinement.

The proof assumes returning calls and prevalidated tokens at fixed offsets per action.
It covers selected escaped names, one save, representative operand shapes and the initial
font and clipping flags. Lexical errors, other component values, names and deeper stacks
have [concrete](../specification/colour_space_pipeline_tests.blood) and
[generated](../fuzz/colour_space_tests.blood) checks. Resource lookup, pattern definitions,
default colour space substitution and rendering are outside this model.

## Path refinement

The [model](path_model_tests.blood) and [adapter](path_refinement_tests.blood) each
cover **1,782 states and 27,361 transitions**. The default modes are page, text,
construction and two pending clip rules. An `Enable` action at the initial
boundary starts a source with [path recovery](../../docs/specification.md#path-recovery).
Four extra modes distinguish the two leading clip rules before and after
geometry starts. Zero through six buffered numbers and nine pairs of device
colour spaces give (5 + 9) × 7 × 9 = 882 active states.

Each active state offers a number, all 19 path words, `BT`, `ET`, `w`, the six
device colour words and EOF. Each rejection preserves the previous state.
Eighteen successful and 882 rejected terminal states idle forever. Strong
EOF fairness models finite input. There is no Release or stuttering.
The independent traversal checks all 882 EOF requests. The model checks
operand consumption, atomic rejection, current-point requirements, clipping
order and termination, preservation of construction through style changes,
and clean EOF. Empty `S` and `n` remain legal in both modes. The extra
placements are a local compatibility policy outside Figure 9.

The snapshot holds the real assembler and terminal status. Projection reads
the recovery flag, both device colour spaces, text and path modes, operand
count and status. Output checks cover the remaining flags, every buffered and
emitted span and the operator. An invalid span always fails. Token positions
are ordered within each instruction. The first four numeric values are
zero or one so that all device components are valid. The proof assumes
returning calls and excludes geometry, rendering, inter-instruction offsets,
numeric parsing, nonnumeric arguments, other operators and specific error
reasons. [Generated cases](../fuzz/marked_graphics_tests.blood) check invalid
parameters, mark and cursor preservation. [Concrete cases](../specification/marked_clip_tests.blood)
also cover text links, graphics and Form restoration and clipping membership.

## Page text refinement

The [model](page_text_model_tests.blood) crosses nine resource environments
(embedded with WinAnsi, WinAnsi alone, bare, symbolic, composite, absent,
a mistyped encoding dictionary, a null encoding and a null descriptor)
with bytes 21, 22 and 80 in hex and scalar caps 0–2. Only 21 has a map entry.
The map ends at 7F. Each read goes directly to an idle terminal state.
Safety checks mapping priority, both kinds of miss, missing metadata, trusted
encoding and atomic scalar exhaustion. Termination needs no fairness.

The [gap option](../../docs/page-text.md#tounicode-gaps) adds 18 calls.
Cross explicit WinAnsi and Type 1 Differences with the same three codes
and three capacities. The adapter checks the declared font source, the
secondary source per record, the original bytes and spans, and the atomic
scalar result. Overwriting the two-scalar hit with X violates
`expand-or-stop` at `Read(GapName, 33, 1)`. Disabling recovery in the
implementation adapter loses the scalar limit at `Read(GapWin, 34, 0)`.
The default gap control remains independent.

Nine document calls add the same codes and capacities with an exact
`/angbracketleft` override at 128. In document mode this yields U+27E8
when space permits. The ordinary reader preserves the outside result.
Ignoring the document override violates `respect-codespace` at
`Read(DocumentName, 128, 0)`. Substituting the ordinary reader in the
implementation check fails on the same edge because the expected scalar
limit disappears.

Another 48 calls select two Type 1 fonts sharing streams but with distinct
identities. Cross Type 1 and Type1C, both readers, the gap option off and
on, room for zero or one program after two maps, and first code 41, 42
or 43 in hex. Code 41 has a declared pair, 42 has only an embedded
assignment and 43 lies outside. The second font always shows 42. Only
the first eligible miss can consume the spare program. The adapter checks
both font identities, input and scalar spans, outcomes and provenance.
Spending the spare on the first hit violates `first-program-miss`.
Disabling the option in the adapter loses the second recovery. Both
counterexamples use `ProgramGap(false, false, true, true, 65)` with zero
stutter. Filter failure charges, aliases and covered glyphs have separate
concrete checks.

The [Adobe glyph sequence option](../../docs/page-text.md#adobe-glyph-sequences)
adds 240 calls. Cross both APIs and option settings with codes 65–67,
scalar caps 0–3 and five sources. Type 1 and Type 3 Differences and a
Type 1 program assign `f_i`, `f_f_i` and `f_unknown`. The compact case
inherits `f_f_i.x` at 66 and overrides the other two codes. The ToUnicode
case maps 65 to X and leaves both gaps intact even with secondary lookup.
Check the complete scalar sequence or atomic limit, code and source spans,
font source, override mask and absence of gap recovery. The names are
fixed. Arbitrary spellings and longer sequences have separate concrete
tests. Every call goes directly to an idle terminal state without fairness.

The Dingbats cases add 18 reads. Cross two subset identities with three
codes and capacities 0–2. Only the matching face and slot 33 map a1 to
U+2701. Slot 34 deliberately misplaces a1. Slot 128 has no assignment.

The [Adobe CID option](../../docs/page-text.md#adobe-cid-maps) adds
84 tagged reads. Cross both settings and scalar limits 0–2 with GB1,
Japan1, vertical Identity, a wrong registry, unknown collection,
external Identity, both RKSJ variants, a collection mismatch, a valid
codespace hole, truncation, an invalid trail and a ToUnicode hit or gap.
The adapter checks page EOF, original code bytes, string, code and scalar
spans, mapping source and exact rejection indices. CID 1050 maps to 北
or π according to collection. Treating it as Unicode must violate
`cid-collection` on GB1 with the option on and limit 1. Ignoring the
option must fail refinement on the same selection with limit 0.
As for the other single reads, terminal success or failure requires no
fairness. The finite proof excludes other CIDs and font program contents.
The [independent reference](../differential/reference.py) checks table
assignments and [fuzzing](../fuzz/adobe_cid_tests.blood) varies code bytes.

Four [TeX programs](../../docs/page-text.md#tex-manual-and-mathematical-symbols)
add 42 single calls with capacities 0–2. Each has an absent byte 128.
For manfnt compare 127 with reflected 126. For LASY6 compare square 50
with extension 58. For wasy10 bind kreuz at 54 and 55 under flags 4 and
6. Only 54 with flags 4 maps in this pair. Also check female and male at 25 and 26 under flags 4. Check the program source, code, spans,
scalar limit and distinction between absent and unsupported slots.
The model assumes the specified clear headers and terminating calls,
with terminal idle and no fairness condition. Header variants and other
assignments have [concrete tests](../specification/tex_face_tests.blood).

The [picture symbol cases](../../fixtures/synthetic/picture.blood) add
54 ordinary reads. Cross scalar caps 0–2 with bytes 33–35 for LCIRCLE10
(program, Differences, and both with declared ToUnicode plus gap recovery)
or bytes 27, 45 and 46 for LINEW10 and compact LINE10. The declared X
wins over an arc. Mismatched assignments, unassigned codes and slopes
keep their respective miss kinds. Check the source, byte, decoded span,
scalar range, gap attribution and exact scalar or capacity failure.
Each read returns to Ready in the adapter and ends in a terminal idle
loop in the model. No fairness assumption applies. Concrete tests cover
the other codes, font versions and malformed metadata.

Nine [Type 1 FontFile environments](../../fixtures/synthetic/pfa.blood)
add 81 ordinary page calls. Each crosses three byte values with scalar
capacities 0–2. Bytes 33, 34 and 128 exercise StandardEncoding, a damaged
XUID, a second encoding, bbding and a counted LF with and without the
Flate option. MarVoSym uses 84, 106 and 128. The untyped descriptor with
indirect lengths uses 33, 34 and 35 with and without compatibility.
Check the program source, byte, span, scalar or precise miss, and capacity.
The model assumes these header forms and one returning call per input,
with terminal idle and no fairness condition. General syntax and the
remaining glyphs have concrete checks.

The standard Latin Type 1 option adds 80 calls. Cross a bare standard name,
an indirect null descriptor, a non-null descriptor, a subset name and an
explicit encoding with both option settings, both APIs,
byte 39 or 128 and a scalar budget of zero or one. Check the mapping choice,
source and output or the first exhausted scalar.

The standard symbolic option adds 120 atomic reads. Cross exact Symbol,
exact ZapfDingbats, a subset of Symbol, a non-null ZapfDingbats descriptor
and explicit Symbol Differences with both option settings, both page APIs,
hex 41, 80 or A0 and scalar capacity zero or one. Only the exact bare
faces qualify. Annex D.5 assigns Alpha and Euro, D.6 assigns a10 and
neither assigns 80. An explicit Z at 41 takes priority, with untouched
slots unresolved. The adapter checks the selected source, byte, spans,
miss category and scalar or the atomic limit error. No fairness is needed.
The remaining slots are covered by [table checks](../specification/symbolic.py).

Eighteen font identity reads cross both page APIs with an indirect base
name, descriptor name or shared name, a mismatched subset prefix, an empty
name, a string, null, a stale generation or a cycle. A matching name with
explicit WinAnsi and flags 32 maps byte `80` to U+20AC. The adapter checks
the map, source and scalar spans or the specific selection error. Each
transaction ends after one read without fairness. Longer aliases and
embedded programs are [concrete tests](../specification/font_names_tests.blood).

The local descriptor option adds 96 tagged reads. Cross typed, omitted,
wrong type, mismatched name, missing flags and contradictory flags with the
option off or on, a direct or indirect dictionary, bytes 65 and 67 decimal,
and scalar capacities zero and one. A symbolic Type 1 Differences entry
maps 65 to B. The adapter checks the decoded bytes, metadata error at
selection 1, scalar limit at piece zero, or the original code and source
span with an unresolved base. Only the named slot may map. The model
requires rejection of an omitted type in strict mode and permits recovery
only for the otherwise valid case. These reads have no fairness assumption.

For §8.4.5, 32 reads cross both APIs, a prior selection or none, an optional
`q/Q` around `gs`, and four resources (opacity, font setting, missing or
mistyped). A single A requires an existing selection preserved by opacity
or restored by `Q`. The model catches trusting the font-setting state.
The adapter catches dropping the opacity selection. Both witnesses start
with a selected font, no save and ordinary extraction. Real calls check the
decoded input, code, font ID, string span and scalar or exact missing-font
location. Indirection, load limits and form scope have separate concrete tests.

Two additional Type 1 program environments add 18 reads at the same three
codes and capacities. One program has an eight-entry FontInfo declaration,
maps 21 to visible space (U+2423) via `visiblespace.alt`, explicitly names
an unsupported sequence (`uni00410042`) at 22 and leaves 80 unassigned. The other repeats slot 21, so all
three codes lack a map. The model catches accepting the first duplicate or substituting U+0020.
The implementation check catches skipping the program. All three witnesses
use 21 with capacity one. Header syntax and stream lengths have separate
parser tests outside this finite relation.

Another 18 reads compare a whole-line comment in FontInfo with the same
assignment outside a comment. Only the commented case preserves the three
slot outcomes above. The active assignment invalidates the entire map.
The adapter includes a UTF-8 credit, a blank line, a duplicated dictionary
operand, two spaces after the name and a literal FSType. One fault reads
Z from the comment and the other discards the valid program. Each is
caught at byte 21 hex with capacity one. This is a one-step model of
metadata effects, with no fairness requirement or general PostScript grammar.

For Type1C subsets, 32 one-step reads cross matching and conflicting
original names, codes A through D, both page APIs and scalar caps zero
and one. `trust-original` wrongly accepts a conflicting name on A at
zero capacity. `drop-subset` loses the valid Z at capacity one. Both
witnesses use the ordinary reader. These checks bound the chosen range
and names, without modelling arbitrary CFF layout or outline programs.

For TeX assembly, 24 one-step calls cross a bar and arrow, both
hook directions, both horizontal braces and a double stack with
aligned or displaced placement and tagged or document extraction.
Only aligned document cases yield one composed scalar. A partial
result retains an unmapped code. The adapter checks the source
length and code spans. The model catches ignoring displacement and
the reader control catches dropping a complete assembly, both on
the bar and arrow. Other fonts, rounding, long shafts, scalar limits
and placement thresholds have concrete or generated checks only.

For the BookMaster fallback, 32 one-step reads cross both APIs and
capacities zero and one with two fonts. Codes 65–68 select SM590000,
a suffixed name, a different GCGID and an absent slot. Only the first
code with matching BookMaster evidence can emit U+25BA. The model
catches mapping the foreign font. The adapter catches dropping the
verified pointer. Both witnesses use code 65, ordinary extraction
and capacity one. The same terminal policy needs no fairness.
Sixteen more document reads cross capacities zero and one with
verified and foreign faces. Code 2 has a declared hit, 1 and 3 are
outside and in-range pointer candidates, and 4 is suffixed. The
adapter checks Differences provenance as well as text and limits.
The model catches trusting the foreign name and refinement catches
losing the verified pointer, both at code 1 with capacity one.
Concrete tests separately exercise malformed evidence and byte budgets.

Eight Type1C manfnt reads vary the version, reader and capacity at
code 127. Eight Type 1 Differences reads vary the reader, capacity
and exact versus suffixed emspace name. Both use the same terminal
policy and the single-code record checks below.

For Type1C symbols, 48 one-step reads cross CMEX10 and Dingbats,
matching and conflicting versions, both APIs and capacities zero and one.
The inputs are 12, 50, 14 or 43, 51, 44 respectively. Only the first two
slots with the right version emit text or exhaust capacity. The third
selects the first glyph by supplement at the wrong code. The model catches
trusting the wrong Dingbats version at 43 with zero capacity. Refinement
catches dropping U+23D0 at 12 with capacity one. Both witnesses use ordinary
extraction. The adapter checks the program source, byte, record and scalar
range on success. The terminal policy needs no fairness. Other DICT forms
and metadata mutations are outside this abstraction.

For Type1C, 96 one-step reads cover a code range, a list with implicit
Differences, a symbolic WinAnsi base with Differences, a duplicate code
and explicit symbolic WinAnsi without Differences in strict and opt-in modes.
Each crosses codes 65–68, capacities zero and one and both page APIs. The
same terminal policy applies without fairness. The model catches emitting
GID 1 at code 65 and the adapter catches dropping the custom epsilon at 66,
both in the range case, untagged with capacity one. Strict explicit WinAnsi
rejects selection. The local option confirms only code 67. Its model fault
accepts code 65 and its adapter fault loses code 67, both untagged with
capacity one. The adapter checks mask membership against the record.
Refinement checks
the projected record, source, code and scalar outcome. Arbitrary DICT and
INDEX layouts, offsets and termination inside a call remain outside the model.

Another 36 reads cross one or two shows of `0021` and caps 0–2 with six cases.
A plain mark emits one A per show. A single replacement emits `fi` once or
suppresses both shows with an empty string. A vertical encoding, a truncated
code and an unresolved `gs` must each fail even inside a replacement.
These reads use the same terminal state policy and require no fairness.

Another 18 reads use the same shows and caps with three named bindings.
A list without replacement text preserves each A, a list with `(fi)`
replaces the whole sequence once, and a missing name fails at the operand.
The adapter checks the name, file string, owner and record spans. Treating
the replacing list as ordinary violates `once-per-scope` with one show and
capacity one. Losing the replacement violates `read-text` / `conform.output`
with one show and capacity two. These are inherited direct dictionaries.
Indirect edges, form scoping, compression and load limits have concrete tests.

For `ReversedChars`, 20 more reads split three distinct Identity-H codes after
the first or second code, using two `Tj` operators or two strings in one `TJ`.
The expansion lengths are 1, 2 and 1. The model mirrors code indices within
each string and checks their exact permutation or atomic rejection at scalar
limits 0–4. These reads also terminate in one step without fairness.

For marked clipping (§14.6.3), 128 further reads pair two separate text
objects in every combination of rendering modes 0–7 under a single
`ReversedChars` or `ActualText` sequence. The model predicts membership for
each object. A visible peer excludes a mode 7 object. Mode 3 always belongs.
Another 128 reads switch from Type 3 to Type 1 for the same pairs and marks.
Under §9.3.6 only mode 3 makes the first show invisible. The second show
is excluded exactly when it uses mode 7 and the first show is visible.
These calls also terminate in one step without fairness.

Another 80 reads cross all eight modes with five shows under both marks.
An empty literal, empty array, single adjustment or two empty strings with
an adjustment show no glyphs (§9.3.6). A single final code in the last
array is the positive control. After a mode 7 pair, only a painted code
prevents reversal of the pair. Between two visible strings, only a mode 7
code splits the replacement. The model uses the same terminal policy.

Sixteen more probes use `sh` at page level in each rendering mode under
both marks. Shading is always visible. It excludes the preceding clip from
reversal and leaves a replacement spanning the surrounding shows intact.
The adapter checks record counts and run IDs to detect a spurious text run.
These are one-step calls with the same terminal policy.

For Type 1 Differences, 528 further one-step reads cross both page entry
points, capacities 0 and 1 and twenty-two codes with six environments. The relation
assigns afii10017.alt (U+0410), an unknown glyph and uniFB01 (U+FB01)
to decimal 65, 66 and 2. Only 39 inherits a base. It selects U+2019 for the
implicit Latin base, U+0027 for WinAnsi and a missing map for a declared
font program. Only 12 of the two vextendsingle slots (12 and 14) selects
U+23D0. Codes 32 and 49 select the overlay U+0337 and digit one.
Code 75 names planckover2pi1 (U+210F). CMEX parenlefttp and parenleftex at 87 and 88 select
U+239B and U+239C. The names uniontext.alt and parenrightbigg at 89 and 90 emit
U+22C3 and U+0029. A ToUnicode map replaces the relation with 65 → X
and twenty-one gaps. TS1 147 and 149 give U+211E and U+2E18 without the map. The four additional codes select congruence at 27
(U+2245), an incomplete arrow at 55 (gap), a reverse turnstile at 97
(U+22A3) and a tie accent at 127 (U+0361). Overlap and overflow reject selection. The model catches
an extension at 14, a plain h at 75, a whole parenthesis at 87 and binary union at 89. Refinement catches
dropping the overlay at 32, the Planck symbol at 75, the extension at 88 or the delimiter at 90.
The whole-arrow fault emits U+21A6 at 55 and violates `bar-stub`.
The reverse-tack adapter emits U+22A2 at 97 and violates the output relation.
Codes 120 and 121 select U+2191 and U+2193, and 124 selects U+1D6A5.
The model substitutes a bare U+2303 at 120 and violates `named-glyph`.
The adapter substitutes U+0237 at 124 and violates `read-text`.
All twelve witnesses use the implicit base, ordinary extraction and capacity one.
No fairness is required. Concrete tests cover the other CMEX names,
MacRoman, indirect fields, aliases, masks and all 256 assigned slots.

For Type 3 Differences, 32 more reads cross codes 65, 66, 2 and 39, both APIs
and both capacities, with or without a ToUnicode map. Without the map,
65 selects B, 66 names an unknown `a66`, 2 selects zero and 39 has no
mapping even with WinAnsi as the declared base. With the map, only 65
maps to X. The adapter checks the resolved subtype, mapping source and,
on the Differences path, all four override bits. Each action ends in one
step with no fairness assumption. The model excludes CharProcs execution
and arbitrary glyph names.

For [EC Typewriter](../../docs/page-text.md#ec-typewriter), 48 more
actions cross an exact letter pair, singleton, altered unshown sibling,
wrong width, ToUnicode hit and ToUnicode miss with both APIs, both option
settings and scalar caps 0 and 1. Only the enabled pair supplies I.
A declared map decides both hits and misses independently of the option.
The adapter checks the input byte, Type 3 binding, source and scalar spans,
outcome or scalar limit. Each action terminates assuming the reader
returns, with no fairness condition. Catalogue membership is abstract.
The complete design tables, other glyphs, gaps, aggregate byte budgets
and ActualText priority have separate concrete checks.

For [pdfTeX TS1](../../docs/page-text.md#pdftex-ts1), 48 one-step
selections cross both APIs, option settings and scalar caps 0 and 1
with an exact bullet, a one-bit mutation, wrong width, unsupported sibling,
ToUnicode hit and ToUnicode gap. The model allows the bullet only for
complete agreement with the option enabled. A declared map decides
both hits and misses. The adapter reads byte 136, checks the font,
mapping, override, input and scalar spans, and projects the outcome
or scalar limit. Each action terminates without fairness, assuming
the reader returns. This abstracts catalogue membership. Other faces,
aggregate budgets and malformed procedures have concrete tests only.

For Type1C PSTricks, 16 additional calls cross matching and shifted
program slots, both APIs, both option settings and scalar caps 0 and 1.
The model detects trusting code 99 at capacity zero. Refinement detects
losing a confirmed code 98 at capacity one. The model abstracts face
metadata, which the concrete checks vary separately.

For the [PSTricks bullet](../../docs/page-text.md#pstricks-bullet), 56
one-step selections vary zero or legacy advance, another name, missing
procedure, conflicting metrics, ToUnicode hit or ToUnicode gap. Each
environment crosses both APIs, option settings and scalar caps 0 and 1.
Only the two agreeing metric declarations can enable the alias. A map
retains priority. The adapter checks code 98, the mapping source,
override mask, input span and result. The model abstracts the decoded
declaration and assumes the call returns. No fairness is required.
Concrete tests cover stream budgets, numeric parsing and malformed
references. The proof does not cover arbitrary glyph programs.

Sixteen TrueType reads use a named MacRoman encoding and an indirect
nonsymbolic descriptor. They cross the same four codes, capacities and
APIs as the direct Type 1 name and require the same assignments.
Sixteen more repeat the cases with explicit Differences and check the
override mask and the euro at DB.

For explicit Type 1 MacRoman, 96 more one-step reads cross both APIs,
scalar limits 0–1 and bytes 80, AD, CA and DB (hex) with a direct name,
an indirect name, a dictionary base, a nonsymbolic font with an embedded
program, a symbolic font and a ToUnicode map. In each of the first four
environments, 80 maps to Ä, AD is unmapped, CA is a nonbreaking space
and DB is the currency sign when capacity permits. The embedded program
assigns Z to the selected byte, including AD. The explicit encoding must
win on every byte. The symbolic font must be rejected.
ToUnicode assigns X to 80 and leaves the rest unmapped. The adapter also
checks the returned mapping policy. No fairness is needed. All 256 codes
have an independent [concrete table check](../specification/macroman.py).

The [adapter](page_text_refinement_tests.blood) builds and opens a fresh PDF,
then runs a whole selection. It checks decoded input, code, page, font ID,
source and scalar ranges, exact output or the specific error. The call retains
no state. Tagged successes also check covered ranges, code width and run IDs.
Reverse-order reads check the source code pool, individual scalar sequences,
string boundaries, run IDs and the original piece index on overflow.
The clipping adapter derives membership from original code offsets or covered
records, checking emitted scalars, string ranges and the replacement interval.
Nested marks, paths, saves, restores and disjoint coverage have concrete tests.
The two-show model has no call stack. [Form tests](../specification/form_clip_tests.blood)
check visibility of images and empty calls, mode inheritance, restoration,
and replacement ranges that cross a return.
The [Type 3 form case](../specification/type3_form_tests.blood) checks inherited
and shadowed fonts across saves, restores and repeated invocations.
The five show variants check record counts and run IDs, pair order, full
replacement coverage or the specific disjoint error at byte 19.

For inline stencil masks, 30 additional one-step reads cross widths 9, 16
and 17, two rows, 3–7 sample bytes and both page readers. Safety requires
four bytes at widths 9 and 16 and six at 17. Each adapter call checks the
decoded bytes and either the following A and its string range or the
`InlineImage` error at zero. Packing across rows incorrectly accepts
`Mask(9, 3, false)`. Dropping the following show fails on `Mask(9, 4, false)`.
Each of the 30 actions runs the reader with omitted, signed, real and
zero-padded Decode values. All four results must agree, including the
following source span relative to the length of each header.
Header aliases, marked membership and arbitrary pixel bytes have separate
concrete and generated tests.

The snapshot and projection are Ready, with 2,633 edges and zero stutter.
This assumes returning calls. Other font combinations, descriptor flags, compressed
maps, general text string decoding, nested scopes, other limits and the
Wasm interface have concrete tests only.

## File reader refinement

The [selection model](reader_model_tests.blood) varies the order of a blank and a
populated leaf, the index (0–2), the local output allowance (0–2) and eight layouts.
A and B each represent one byte. Four layouts use A, AB, BA or AA. The other four
attach a file specification to A, either direct, indirect, indirectly null or undefined.
The invariants check page selection, null semantics, rejection of external data, sequence
and aggregate capacity over 144 actions.

Another 192 actions select A compressed in a single valid zlib member on page 0.
They cross three [ending policies](../../docs/file-reader.md#counted-flate-line-endings),
eight suffixes inside the declared length (empty, LF, CRLF, CR, LF twice,
space, LF then space or exclamation mark), four outside separators (empty, LF,
CRLF or CR) and capacities 0 and 1. Zero capacity fails before trailer validation.
At capacity 1 the model checks that any counted ending is permitted and adjacent
to the keyword. Each of the 336 actions reaches a terminal state with an idle
self-loop. No fairness is required.

The [implementation check](reader_refinement_tests.blood) opens a fresh classic
file for every action. It checks both page IDs, the selected result or typed error,
every output byte, stream ID, encoded extent, next offset and decoded span.
The generator records source starts as it writes each stream. Each call
overwrites the prior observation. Snapshot and projection are one Ready state
with 336 edges and zero stutter. This assumes atomic termination. The compressed
cases use a fixed member and an indirect length. They exclude DEFLATE internals,
other tree shapes, repeated calls on one reader and the Wasm bridge. Checksum
damage, predictor stages and repeated Forms have [concrete tests](../specification/flate_eol_tests.blood).

## Flate LF refinement

The first 576 requests in the [local policy model](flate_lf_model_tests.blood) assume one outer EOL
and a single Flate filter. It crosses LF, CRLF or CR outside the declared
extent with the file model's eight inside suffixes, three modes, the separate
flag, valid or damaged Adler-32 and an encoded budget equal to the extent
or one short. The budget applies first. Strict decoding rejects excess bytes
before comparing the checksum. The opted-in consumer checks the checksum
before accepting an empty suffix or one LF. Only CountedEol with the flag
and an outside LF or CRLF can accept that LF. Each read terminates in a
self-loop without fairness.

The [adapter](flate_lf_refinement_tests.blood) opens a fresh classic file with
an indirect length for each of these 576 reads. It checks the typed error or the
byte A, stream ID, both ranges and next offset. It replaces the prior result
on every read. Snapshot and projection share one Ready state with no stutter.
Another 96 requests exercise the framed empty Form path, including a
missing separator. The adapter compares failure or zero output and the
unchanged member bounds. The `require-form-gap` and `skip-adjacent-form`
controls reject an incorrect separator requirement in the model and adapter.
The full refinement has 672 transitions. Calls are assumed to terminate.
The graph excludes DEFLATE internals, arbitrary members, nested Form execution,
fonts and Wasm. The [concrete cases](../specification/flate_eol_tests.blood)
cover malformed framing, Forms, maps and excluded font programs.

## Catalog refinement

The [model](page_objects_model_tests.blood) offers one page with two streams.
Four bits select direct or indirect contents array, stream order, local rotation
zero or inherited −90, and inline or inherited resources. Each of the 16 inputs
is offered with an omitted, indirectly null or undefined root parent and with six
separate faults. These are a non-null root parent, a wrong child parent generation,
a rotation alias cycle, a non-stream, a lookup generation mismatch and a local limit
of one stream. Safety checks order, array identity, rotation, resource ownership and
the exact rejection. The 144 terminal states idle forever. No fairness is needed.

The [implementation proof](page_objects_refinement_tests.blood) constructs fresh bytes,
parses them with the Blood object reader and invokes the catalog adapter and walker
on each action. It checks the above observations plus page, parent and stream identities.
One Ready snapshot and projection suffice because every call uses a fresh index and
overwrites the observation. All 144 edges are checked with zero stutter. This assumes
atomic termination. It excludes arbitrary dictionaries, other tree shapes, file lookup,
payloads, general budget exhaustion and the browser bridge.

## Page tree refinement

The [model](page_tree_model_tests.blood) offers one complete graph per action. A root has
a branch containing A and a direct leaf B. Five independent bits choose child order,
rotation on the root (90), branch (−90) and A (0), and a stream on A. Each combination
is run intact, with either count wrong, with B duplicated, with a back edge to the root,
and with a two-level cap instead of three. Two more forms enable repeated
siblings and append B, with the root count set to either three or two.
Only three succeeds. The 256 actions lead to distinct terminal
records with idle loops. No fairness is needed. Invariants check order, nearest rotation,
page-local streams and the rejection category. The model assumes atomic termination.

The [adapter](page_tree_refinement_tests.blood) invokes the entire Blood walker with a fresh
typed resolver. Its exact graph has one Ready state and 256 edges. The call has no persistent
state. The snapshot and projection are Ready, the observation is overwritten per call,
and there is no stuttering or model idle call. Refinement compares all page identities in
order, rotations and stream identity or absence, or the exact count, repeat or depth error.
This excludes other shapes, attributes, array contents, arbitrary sizes and termination
inside calls. Concrete tests and generated trees cover additional cases.
The `deduplicate-kids` model fault loses B’s second position and violates
`sibling-occurrence`. The `reject-sibling` adapter fault forces strict traversal
and returns Repeat. Both witnesses use a valid three-position request with
the five bits clear.

## Document refinement

The [model](document_model_tests.blood) starts with object zero free and two live objects.
An update replaces 1 and retains, replaces or frees 2. Cross those three choices with root
number 1 or 2, generation 0 or 1, size 3 or 4, a valid link or self-link and a total row
budget exact or one short. Four more actions add a new catalog 3 with generation 0, 1,
42 or 65,534. Only zero is legal. Five more add a free row at those same generations
or 65,535. Only zero and the retired value are legal. Each atomic action reaches a terminal observation with an idle
loop. No fairness is required. Invariants check cycle rejection, the local budget, coverage,
root identity and precedence of the newest row. In this domain those errors take priority
in that order, including a stale root combined with a coverage gap.

Forty hybrid requests cross the opt-in with four budgets and five layouts.
An empty update selects eight five-byte rows over a nine-row table. The
table retires the hidden owner and its single packed member. Change the
member to reusable, disagree on a visible address, change the owner or slot,
or leave all intact. With the option enabled, charge both sections before
comparing identities. Shorten the row, encoded or decoded allowance by one
or supply the exact limits. The same terminal and fairness rules apply.
Another 63 requests vary the three Info entries independently among omission,
direct null and two references. The all-omitted case already occurs above.
Only three effective absences or three identical references agree. Both the
model and implementation faults reject a null in the supplemental stream
when the other two dictionaries omit Info. Physical framing, other metadata
and member values have separate concrete tests.

Forty-eight Annex F classic requests cross the two opt-ins independently,
six or five rows of budget and six cases. Four high and two low rows
form the index. Leave it intact or change the total, low size, low object
identity or `/T` to 459 or 457. Table F.1 gives 458. Only the extra row-start
option admits 459. With linearization disabled, all forward rows fail.
Otherwise check total, shared budget, low size, offset and identity in order.
The same terminal and fairness rules apply. With six rows, `trust-split`
admits 459 without the second option and `accept-nearby` admits 457 with
both enabled. Each violates `split-index`. The adapter controls `lose-main`
and `ignore-row-start` fail on the intact file and on 459 with both options.

Seventy-two paired stream requests use five high and two low rows, one
revision and no filters. Cross the compact option with three heads (standard,
all zero or linked to a live row), three self-entry cases (correct, wrong
front address or wrong main address) and four budgets (exact or one row,
encoded byte or decoded byte short). The standard file uses five-byte rows
and the other two use four. Check combined budgets before the head and both
addresses. Only an enabled compact option admits the all-zero head.
Ignoring the main self-entry violates `paired-streams` on the exact-budget
standard file with that address wrong. The `lose-front-self` adapter fails
on the intact standard file with compact mode off. Hint framing, compressed
members, repeated trailer keys and page agreement have separate concrete tests.

The [stream domain](document_stream_model_tests.blood) adds 1,536 single-section requests.
Cross PDF 1.4, 1.5 and 1.7, four self-entries (correct, wrong offset, wrong generation,
free), catalog before or after the stream, live or stale root and four budgets (exact or one row, encoded byte or decoded
byte short). Cross these choices with strict and opt-in handling and four free heads.
The standard head has generation 65,535 with widths [1 1 2]. With [1 4 1],
use (next, generation) pairs (0, 255), (1, 255) and (0, 254). Only the first
pair qualifies in these files since object 1 is the live catalog.
Checks run in order of version, budgets, free head, identity and root.
Each complete request has the same terminal and fairness rules as the classic domain.

Another 32 requests cover an initial stream without its own final row.
Both three- and four-byte addresses use no generation column. Cross the
local opt-in with exact input, a different owner, nonzero generation,
linked head, extra gap, wrong body address, stream as root and one row
short. The model checks the header against the missing number, then the
adapter checks all entries and the trailer boundary or the exact error.
Trusting another owner fails on the narrow enabled owner case. Disabling
the option in the adapter fails on the narrow enabled exact case.
These requests share the terminal state rule without fairness.

A further 72 requests exercise compact links with widths [1 2 1]. Object 0
points to 3 or 4. Each of the two free rows points to 0, 3 or 4. A second
revision omits the head and either inherits row 3 or sets its link to one
of those three values. Only the two permutations ending at zero qualify
in both revisions. The invariant checks that the first target names the other
free entry, the second returns to zero and the update preserves that order.
Retired entries, reuse and longer chains are outside this finite domain.

The [classic](document_refinement_tests.blood) and [stream](document_stream_refinement_tests.blood)
adapters serialize 105 classic updates, 103 hybrid files, 48 split tables, 72 paired streams, 1,536 three-row unfiltered files, 32 omitted-self files,
72 two-revision histories and 18 saves over a paired table, paired stream or
hybrid base. Each save replaces or deletes object 5 with exact resources,
one fewer row or one fewer revision. The controls detect trusting a stale
base and returning an obsolete row. Each calls the Blood
loader and checks exact errors or every entry, root, version digit, counts and trailer end.
Each call overwrites the observation. The snapshot and projection stay Ready, with one state,
2,150 edges, zero stutter and no concrete idle call. These include 144
two-revision cases for a linked generation-zero head with four-byte
offsets. The model varies the head, two free links and one update.
`rewrite-zero` admits a changed free list and `ignore-linked-zero`
rejects a valid inherited list. Both have named counterexamples.
The check assumes calls return.
It excludes catalog contents, arbitrary spellings, decoding, deeper histories and other limits.
[File tests](../specification/document_tests.blood) and [forward replay](../fuzz/document_tests.blood)
cover additional layouts.

## Cross-reference refinement

The [adapter](xref_refinement_tests.blood) serializes each of the [1,800 row and trailer choices](#cross-reference-entries), calls the real `read_at` at byte 9 with a one-entry budget and supplies a known four-byte dictionary extent to `finish` on success. It checks the section offset, row count and position, dictionary handoff, absence of a final footer, object number, generation, typed field and rejection class. The graph has one `Ready` state and 1,800 edges. Each call overwrites the previous observation. The snapshot and successor carry no state, with no stuttering. The model's terminal idle loop needs no concrete call.

This requires each call to return. It excludes footer discovery, dictionary interpretation, stream detection, longer tables and general arithmetic. [Concrete cases](../specification/xref_tests.blood) and [generated layouts](../fuzz/xref_tests.blood) exercise these reader boundaries separately.

## Name refinement

The [adapter](name_refinement_tests.blood) calls the [name reader](../../src/name.blood) at offset 1 for every
[input and capacity](#names). Its graph has **1 state and 14,043 transitions**. Every call is legal.
The snapshot and projection are always `Ready`. A call overwrites the observation and starts with a fresh
guarded destination. There is no stuttering or parser action for model-only `Release` and `Idle`.

`Spec.try_refine_out` checks the absolute end, decoded count, every output byte and both guards, including
unchanged storage on typed errors. The faulty adapter consumes the next slash after an empty name.
This assumes each call returns. The proof excludes invalid start offsets, other bytes, longer inputs,
the browser bridge and tokenization. [Concrete cases](../specification/name_tests.blood) and
[fuzzing](../fuzz/name_tests.blood) exercise those byte, offset and length boundaries separately.

## Hexadecimal string refinement

The [adapter](hex_string_refinement_tests.blood) calls [`read`](../../src/hex_strings.blood) at offset 1
on every input and capacity in the [model](#hexadecimal-strings). The exact graph has one `Ready` state
and 11,312 self-loops. Each action overwrites the result and buffer. There is no persistent state to save.
The projection is always `Ready`, with no stuttering. `Release` and `Idle` have no implementation actions.

`try_refine_out` compares the absolute end, written count, output bytes or error, unused space and two guard bytes.
The adapter fault advances one byte too far on success. The proof assumes each call returns and covers only
this domain. [Direct tests](../specification/hex_string_tests.blood) and [fuzzing](../fuzz/hex_string_tests.blood)
exercise other offsets, bytes and lengths. Tokenizer dispatch and the Wasm wrapper are outside the proof.

## TJ array refinement

The [adapter](tj_refinement_tests.blood) offers the [real array reader](../../src/tj.blood) all 936 inputs of the [TJ model](#tj-arrays). It serializes the symbols as `(p)`, `<71>`, `-7`, `.5` and `x` followed by spaces. An unrelated leading byte places the opening bracket at offset 1. Completed arrays have an adjacent `TJ`. The decoder supplies only the two known string events. The outer scanner, number reader and array assembly run in Blood.

Each call overwrites the observation and returns to the single stateless `Ready` snapshot. Idle has no parser counterpart. Exact exploration and zero-stutter `try_refine_out` check the returned error or all ordered values, spans, decoded bytes, counts and next cursor. The wrong-cursor control stops on the first closing bracket. The check assumes calls return. It excludes string decoding, arbitrary syntax, larger inputs, scratch contents on error, the browser bridge and instruction semantics.

## ASCII85 refinement

The [adapter](ascii85_refinement_tests.blood) calls the [decoder](../../src/ascii85.blood) once per
[model action](#ascii85-groups) with the final marker and a guarded destination of the specified size.
Every candidate is a legal call. Compare status, consumed and written counts, every output byte and both guards.
Failures on a completed tuple or a misplaced `z` precede EOD. A partial group needs both marker bytes.
Each call overwrites its observation and returns to the single stateless snapshot. Release and Idle are
model-only steps. The graph has **1 state and 2,425 transitions** with zero stutter.
The proof assumes terminating calls. It excludes arbitrary lengths, other digits, multiple groups,
whitespace and damaged framing. See the [concrete checks](../../docs/specification.md#ascii85decode).

## ToUnicode refinement

The [model](tounicode_tests.blood) offers a complete map and a query. Both codespaces
(`10`–`15` and `0010`–`0015`) are available. It crosses two source widths, three starts (17–19),
two query widths, six query values (16–21) and thirty-three forms. Eight cover a singleton, three consecutive
BMP values, three supplementary values, a three-item array including a sequence, a short array, a
last-byte overflow, an unpaired surrogate and reversed bounds. Four put an empty range before
a singleton or an empty character block after it, in strict and compatibility modes. Two
check a mismatched terminator and an empty map. Four cover two legacy CIDSystemInfo
spellings, a missing field and a bare key in strict mode. Four cover the local
[font path option](../../docs/specification.md#font-paths-in-cmapname) with a
rooted or drive-letter path, the rooted path in strict mode and a path split by
whitespace. Four check an outer dictionary capacity of 256 in both modes,
capacity 257 with the option enabled and a 101-entry block under capacity 256.
Seven cover [legacy resource wrappers](../../docs/specification.md#legacy-cmap-wrappers).
Three use a flattened font path, a directory with a space or a horizontal
identifier. One splits the registration operator. The remaining three
check strict rejection and doubled spaces in a name or registration.
Separately, 15 requests
query 03B2, D7FF, D800, DFFF and E000 against the complete BMP identity map in both
modes and a map with a changed final row in compatibility mode.
An invariant enumerates expected values and checks exact rejection, width and membership
independently of the model's offset arithmetic. After one observation, Release must retain the
result. Seven additional forms each add three queries. A complete 128-entry byte map
is enabled, denied or ends with a duplicate. Four full-width maps exercise a
scalar carry, a supplementary destination, overflow and a surrogate crossing.
Each of the 28 terminal results idles. No fairness assumption is needed.
The graph has 1 + 2,412 + 28 states and 2,412 + 2,412 + 28 edges.

The [adapter](tounicode_refinement_tests.blood) serializes each request, calls the actual reader and,
on success, looks up the original code bytes. A single Ready state has 2,412 self-loops. Snapshots
have no retained input or cursor. The output checks complete consumption, exact errors, misses and
all scalar values. Release and Idle are model bookkeeping. No stutter is allowed. Two negative
controls use code `11` queried as `0011`. The model forgets width and the adapter strips the
leading zero. Two more use a one-byte query `10` against singleton `11`. The model accepts the
wrong terminator and the adapter enables compatibility in strict mode. Another model
fault emits D800 while its adapter control disables identity handling at 03B2.
One pair accepts incomplete CIDSystemInfo or ignores the header option. Another
pair joins a split font path or forces path handling in strict mode. Both pairs
query code 10 against 11. Another pair widens a mapping block or accepts capacity 256
in strict mode, also querying 10 against 11. The last pair accepts a double
space in `define  resource` or disables the legacy wrapper option for a
flattened path. Four further controls skip byte ordering, check only the first
destination or disable one of the two new options. Each fails on query zero
in its respective map. All eighteen controls require exact first requests.
These checks assume each call returns. They exclude mapping spans, arbitrary syntax and
lengths, other metadata, other resource limits and Wasm.

## Resolver refinement

The [model](resolver_tests.blood) requests object 2 at generation 0 or 1. It crosses four entries
(absent, free, live generation 0 or live generation 1) with five header cases (matching, wrong number,
wrong generation, wrong keyword or out-of-file offset), two bodies (numeric or invalid), three endings
(complete, missing or joined to a regular byte) and two local windows (whole input or zero).
The 480 observations each release to one of ten terminal outcomes. Idle preserves that outcome.
No fairness is needed. Invariants check undefined references, access bounds, identity and complete framing.

The [adapter](resolver_refinement_tests.blood) constructs a sparse map and a concrete fragment per request,
calls `resolve` with `Numbers` and compares each null reason, error or complete identity, value and both ranges.
The exact graph has one stateless `Ready` snapshot and 480 edges. Every request is legal. The output is
overwritten on each edge and cleared on reset or restore. Release and idle are model-only, with no stuttering.
This assumes returning calls. It excludes arbitrary lengths, stream and dictionary providers, xref parsing
and recursive traversal. Concrete and generated tests separately exercise arithmetic, aliasing and nonzero offsets.

## Object stream refinement

The [model](object_stream_model_tests.blood) offers two members of stream 4.
Cross a limit of one or two, second identity 7 or a duplicate 9, offsets
0, 1, 2, 3 or 8 after a two-digit integer and one space, a boolean, bare
reference, extra value or open array as the tail, indices 0–2, requests
for 7 or 9 and stream numbers 4 or 5. The first member is 9 at offset 0.
Offsets 2 and 3 both select the tail, starting at the separating space or
at the next token. The local limit, unique identities, complete values and
row agreement determine rejection or the selected value. Each of 960
actions reaches an idle terminal state. There is no fairness requirement.

The [adapter](object_stream_refinement_tests.blood) reads the two dictionaries,
one binary type 2 row and the object stream, then performs lookup on success.
Each action starts and ends at the same stateless root with no stutter.
Compare the exact error or the pairs, root value, decoded source, node and
byte ranges and selected node. For either accepted offset the boolean has
source [11,15). The proof assumes returning calls. Larger
headers, other values, scratch exhaustion and filters have concrete tests.
File-level discovery and revision selection are outside this domain.

## Cross-reference stream refinement

The [model](xref_stream_model_tests.blood) has two request families.
The first fixes object 1 at file byte 10, generation 0.
Object 2 or 4 follows. Cross five type fields (absent or 0–3), two middle values
(6 or 262), three last fields (absent, 0 or 7), both object numbers, two sizes
(2 or 300) and four bounds (exact, one byte short, one extra byte or a single
output slot). Missing numeric fields other than the type use zero. Each of the
480 requests leads directly to an idle terminal state. Safety checks distinguish
four locations, an ignored second row and three errors. With size 2 a single
output slot suffices, even though both rows must be present.

The other 352 requests each offer just object zero with size 2, one output slot
and exact bytes. Cross both APIs, types 0–3, links 0 and 1, and generations
0, 254 and 255 for widths `[1 n 1]` with n from 1 to 5, `[2 4 1]` and `[1 4 2]`.
Include 65535 for the last layout. Require a free head with generation 65535
except for [opt-in heads](../../docs/xref-streams.md#compact-object-zero)
with n from 2 to 4, link 0 and generation 255. Link 1 has no target in these single-row sections.
Acceptance and rejection both lead straight to idle. Neither family needs fairness.

The [adapter](xref_stream_refinement_tests.blood) parses each dictionary
and reads the corresponding binary fields. Its one stateless root has 832 edges,
zero stutter and no persistent cursor. Compare retained rows, object numbers, every
location field, width, size and count or the precise error. For accepted heads
also require no resolver entry. Discard scratch on error. This assumes returning
calls and excludes other field widths, invalid dictionaries, positive object
resolution, object stream contents and revision handling.

## Text run refinement

The [model](run_model_tests.blood) enumerates three outer and three inner choices (two simple
fonts and one Identity-H), six forms of the first show and local piece caps 0 through 5.
Each page saves the outer choice, selects the inner, shows in one object, restores and shows
one complete code in another object. The first show is a two-byte `Tj`, either quote with one
byte or one of three `TJ` arrays. Two arrays contain a one- or two-byte string followed by
an adjustment and empty string. The third has adjacent one-byte strings. Safety requires
rejection of each incomplete pair before the piece check, or the selected and restored
identities and exact piece count or first short run. Every call terminates in success or
rejection with an idle loop. No fairness assumption is needed.

The [adapter](run_refinement_tests.blood) has **one state and 324 transitions**. It reads typed
instructions through the Extended pipeline, calls [assemble](../../src/runs.blood) and compares both counts,
the entire pool, every piece including its spelling span, or the exact length or limit error
and instruction index. The page call retains no state. Reset and restore clear its observation. Idle is model-only.
Each call must return, with zero stuttering. The domain excludes malformed syntax, arbitrary strings,
more stack frames and other caps. [Generated tests](../fuzz/run_tests.blood) exercise depths 0–32,
binary codes, arbitrary splits of up to 48 bytes, escaped names and short budgets separately.
[Concrete tests](../specification/run_tests.blood) also check stale binding rejection for both
encodings and restore Identity-H after a marked path, colour, `gs` and simple-font show.
These interactions are outside the text run graph.

## WinAnsi refinement

The [model](winansi_model_tests.blood) offers one byte from 00–FF and then idles forever.
It checks the undefined range, bullets, duplicate glyph meanings and printable scalar ranges.
Every path terminates after one lookup without fairness. The D.2 extension is in byte order.
The separate [reference check](../../docs/winansi.md#from-glyph-names-to-text) verifies the assignments.

The [adapter](winansi_refinement_tests.blood) uses the stateless byte domain with one fixed
TrueType binding, no Differences and no ToUnicode. Its **one state and 256 transitions** compare
both character fields and the actual FontMap outcome and scalars with the model at zero stutter.
Only the binding persists. Reset and restore clear the observation. Calls must return.
Font selection, other widths, CMap priority and run budgets have concrete tests only.

## Extraction refinement

The [model](extraction_model_tests.blood) enumerates ordered pairs of nine symbols at scalar budgets
0 through 4. Three codes represent a two-scalar sequence, a second font using the same byte, and a
leading-zero variant mapped to a space. The other symbols represent an adjustment, an empty mapping,
a missing map, a code outside the codespace, an unmapped code and a surrogate destination.
The invariant checks ordered outcomes and the first rejected piece, including budget priority over
invalid scalars. Each call enters a terminal state with an idle loop. No fairness assumption is needed.

The [adapter](extraction_refinement_tests.blood) has **one state and 405 transitions**. Each action calls
the [public API](../../src/extraction.blood) with a two-piece limit, fixed source spans and synthetic fonts.
There is no persistent state. Reset and restore clear the last answer. The check compares every record,
scalar, error and index with the model, with zero stuttering. Idle is model bookkeeping. Each call and
lookup must return. This bound excludes arbitrary providers, longer codes, malformed input spans,
other budgets and layout. [Generated cases](../fuzz/extraction_tests.blood) check code lengths 1–4,
regrouping and splitting batches, scalar offsets and short budgets separately.

## Indexed stream refinement

The [model](loader_model_tests.blood) crosses ten length sources (direct, indirect, chain,
cycle, absent, free, stale, negative, real and short) with two spellings of the key,
nine ordinary bytes or an embedded closing word, correct or joined closing marker and
a local budget of one or three lookups. Each of 160 requests reaches an absorbing
terminal observation. No fairness is needed. Invariants check the budget, target
classification and exact declared extent independent of payload spelling.

The [adapter](loader_refinement_tests.blood) builds indexed fragments and calls
`visceral.resolver.load`. It compares errors or the full dictionary tree, decoded
key, identity, body, object and encoded spans. All calls start and finish at a single
stateless snapshot. Reset and restore discard the observation. Each call replaces it.
Idle is model-only. There is no stuttering. This assumes returning calls and excludes
arbitrary chain lengths, byte decoding beyond this key, filter interpretation and
xref construction. Concrete tests cover root aliases, longer inputs and shared targets.

## Compressed lookup refinement

The [model](packed_model_tests.blood) starts with an integer in the second
of two slots. One action requests it in the original file or after replacement,
deletion, a wrong or out-of-range slot, owner replacement or owner deletion.
Cross those seven histories with generations zero and one and local limits of
one or two lookups and members. Each action reaches an absorbing terminal
state. No fairness is needed. The invariants require current generation and
location, sufficient budgets and the exact value or failure reason.

The 56 lookup requests are joined by 64 §7.5.7 histories. Cross the initial
status of number 7 (free or live), zero or two ordinary replacements,
zero or two omitted rows in sparse updates, strict or compact heads and four
roles (member, owner, owner written before the final member row, ordinary).
A free origin permits only ordinary reuse. Each of these histories calls
`reader.open` and checks either `Document(.Identity)` or the current root,
revision count, page, content bytes and exact source coordinates.
The combined model has 121 states and 240 transitions. Its refinement has
one ready state and 120 edges.

For the original requests the [adapter](packed_refinement_tests.blood) builds each binary history and
calls `document.load` and `resolver.load`. It compares null reasons, errors or
the complete integer node, identity, wrapper, slot, encoded and decoded spans.
The concrete state always returns to ready. Each action replaces the observation.
Reset and restore clear both observations and the replacement offset. Idle is model-only
and no stuttering is allowed. This assumes returning calls and excludes arbitrary
histories, decoding filters, general object syntax and page traversal. The
[complete greeting](../specification/packed_tests.blood) tests those
last steps separately.

## Page font refinement

The [model](font_model_tests.blood) selects `/F` in two resource contexts.
The first maps `41` to Z. The second crosses inline or indirect resources,
category and font, two total decoded-byte budgets, and nine cases before
applying the budget (B, unmapped, outside, no map, cycle, stale reference,
ordinary object, missing name and null font). The local budget covers either the first
map alone or both. Invariants check resource isolation, errors and budget
precedence. Thirty-six further actions use inline resources and category, an
indirect font and enough budget. They cross simple or composite, strict or
opted in, and nine source shapes. A partial declaration has a one-byte
source. A full declaration has one-byte, two-byte or mixed sources, a
final padded space, an incorrect space destination, a space collision,
a zero-padded sequential range or a range in row 01. Only the opted-in
simple font may recover one-byte sources, the trailing space or the
zero-padded range. The adapter queries the space or the upper endpoint.
Valid two-byte maps remain usable on a composite font. Each transaction reaches an absorbing
terminal state without fairness.

Twelve actions cross simple or composite and strict or opted in with
three probes for `00–EF` followed by `F000–FFFF`. Query `41` or `F0`
when only `41` is mapped, then query `41` with an additional mapping
for `F000`. Only the opted-in simple font with an unused second range
may recover. Its `F0` remains outside. Composite maps retain both ranges.
The concrete tests cover the remaining high bytes and gap sources.

Another 192 actions give the second map one complete zlib member. Cross three
separator policies with eight counted suffixes (empty, LF, CRLF, CR, two LFs,
space, LF plus space or `!`), four outside gaps (empty, LF, CRLF or CR) and
both budgets. Exhaustion stops inflation first. Otherwise an exact member or
one permitted separator immediately before `endstream` yields B. Any other
suffix gives a malformed Flate error.

The [adapter](font_refinement_tests.blood) has **one state and 384 transitions**.
Each action builds a fresh index and table, calls the [provider](../../src/page_fonts.blood)
twice and checks the first mapping after the second selection, both IDs or
rejection without a second entry, and the second lookup or error. Reset and
restore clear the observation. No table survives a transaction. Idle is
model-only, with zero stutter and returning calls assumed. The proof excludes
arbitrary dictionaries, composite segmentation, other compressed payloads, filter chains, arbitrary range lists, longer
sequences and page traversal. [Concrete tests](../specification/page_fonts_tests.blood) cover
a compressed stream and a shared page program separately.

## Named XObject refinement

The [model](xobject_model_tests.blood) crosses inherited inline or local indirect
resources, an inline or indirect category, seven binding cases and budgets of
1, 3 or 4 indexed requests. Local resources shadow inherited names. Invariants
check the selected kind, exact budget boundary and missing, malformed or
unsupported results. Each call terminates with an idle loop. No fairness is needed.

The [refinement](xobject_refinement_tests.blood) builds indexed fragments and
compares the complete descriptor or error for all 84 calls. Each case also
checks the same outcome after resolving a different image in that scope.
The second request must pay the full path cost even when decoded names are
available. Charging one lookup for an indirect category first fails on
an inherited scope with a missing name and a budget of one. A single stateless
snapshot represents the caller before and after a returning call. Reset and restore
clear the observation. Idle is model-only and no stutter is allowed. This assumes
a supplied page scope and index. Alias chains, other dictionary shapes, arbitrary
names and payloads are covered separately by concrete and generated tests.

## Form invocation refinement

The [model](invocation_model_tests.blood) offers a page transaction with one
or two calls and zero through four available invocations. The seven targets
cover an image, a nested form, a local image shadowing that inner form, a
self-call, a missing binding, an unknown subtype and an unsupported operator.
Every attempted call costs one unit by local policy. Invariants check explicit
errors, multiplicities and restoration of the caller's font. Each transaction
reaches an absorbing terminal state without fairness.

Four further transactions vary scope and the last operand of a form's
`[() -12 <>] TJ`. An empty final string contributes no glyph. With `<43>`,
the form shows a C. In a caller's replacement a mode-7 C separates the two
covered strings. Inside a form's reversal a mode-0 C excludes a mode-7 pair.
The enclosing `Do` is outside that local mark. The same terminal rule applies.

The [adapter](invocation_refinement_tests.blood) opens an independent file
for each of **74 transitions from one ready state**. It checks mapped order,
source bytes, object and run IDs, selected font and errors from the actual
page reader. Reset and restore discard the last observation. The idle loop
is model-only, with zero stutter and returning calls assumed. The proof excludes
arbitrary graphs, alias resolution, compression and byte budgets. The
[concrete tests](../specification/invocation_tests.blood) exercise those separately.
The marked adapter checks a caller resuming at a smaller decoded offset,
the adjustment, returned run, code order and replacement or disjoint error.
The [mixed example](../specification/type3_form_tests.blood) checks exact
record, scalar and source ranges across two returns. An [offline browser
test](../../playground/test_browser.py) follows those links in execution order.
The [nested font test](../specification/form_font_tests.blood) checks reuse
after a return and the exact binding limit across repeated calls.

## Proof rules

For a new or changed model, derive the transitions from the standard independently of parser helpers and fixture answers. State the input alphabet, bounds, resource policies, fairness assumptions, safety invariants and liveness obligations. Distinguish local resource policies from ISO requirements.

[Blood verify v0.0.28](https://github.com/anomalyco/blood/tree/v0.0.28/pkg/verify) is pinned as a test dependency. The [shared driver](proof_tests.blood) builds a single-rooted, exact graph for each model.

1. [Breadth-first exploration](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/verify/space.blood) checks every reachable state and rejects deadlocks. There is no depth cutoff or symmetry folding. The 50,000-state guard is a resource limit. Hitting it before exhaustion fails the check.
2. [Liveness](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/verify/liveness.blood) checks that every admissible run eventually stays in a terminal state. Success and explicit rejection are both terminal. Terminal states have an idle self-loop. A `Release` action discards the previous edge's observation and preserves its result.
3. Require [`assert_proved()`](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/verify/assert.blood) for every positive obligation, including safety and liveness. `Bounded`, `Unknown`, `Sampled` and `Violated` all fail. Review changes to the input alphabet, state count and transition count before updating the [coverage manifest](report.py).
4. Add an intentional fault for the rule under test. Require the expected violation identity and the exact trace or repeating cycle. A timeout, unrelated failure or missing transition cannot satisfy the control.

For lexical boundaries, plain tokens, literals, operators, graphics, paths, colour spaces, compatibility sections and marked content we assume a finite source. Strong fairness on the EOF action means that if input requests recur infinitely often, the source must eventually signal EOF. This rules out an endless supply of new input. An internal loop that never requests input can still violate liveness. The other 33 models require no fairness assumption.

## Independent checks

A cleanup action can change the reader to another *valid* state. A state count alone cannot detect this error. The [proof driver](proof_tests.blood) now checks the source and actual destination of every `Release` before merging equivalent states. A refusal or an incorrect result reaches a dedicated failure state. Each model states which fields must survive and which observations must clear.

The [second traversal](crosscheck_tests.blood) calls the same models directly without using the verification library’s graph or liveness algorithms. It reconstructs the graphs, checks 45,600 releases and writes the edges under `.reports/verification/graphs/`. The [Python check](crosscheck.py) verifies that every state has a successor and every terminal state remains terminal. It checks that every fair EOF forces termination. Any infinite fair run that avoids termination must then eventually avoid all EOF-enabled states. The remaining nonterminal graph must be acyclic. A deliberately broken recovery loop must fail this check on the repeating Skip action.

Both traversals share the model definitions. Neither establishes that all PDF rules have been modelled. `make verify-library` separately runs the 310 self-tests in the locked Blood library. A missing package, a change in test count or a skipped test fails the check.

## What the models cover

### Lexical boundaries

All 256 byte values and EOF are offered in each of gap, regular run and comment modes. The transition uses a byte table. The invariants independently classify numeric values. They check that the six whitespace bytes separate tokens, regular runs end exactly at a boundary or EOF, and the nine non-comment delimiters are handed off once. A percent sign starts a comment, which suppresses all output until CR, LF or EOF. CRLF leaves the reader in a gap.

The model forgets spelling and length. It treats delimiter handoff as atomic. It does not assemble names, numbers, paired delimiters or nested objects.

### Numbers

An atomic `Read` offers every string of zero through five bytes drawn from `0`, `2`, `+`, `-`, `.` and `x`. This gives 9,331 choices, including empty input and malformed suffixes. Two digits exercise zero and nonzero place values. The model splits around a period, interprets the digit strings separately and records rejection, an integer or an exact number of ten-thousandths. At most four digits follow the point. A separate right-to-left invariant checks sign, digit count, punctuation, kind and positional value.

`Release` must discard the spelling and preserve the result. All paths reach a terminal idle loop after two actions. The graph contains one root, one observation per spelling and 115 distinct terminal results. There is no EOF or fairness assumption. This bound applies only to exploration.

### Cross-reference entries

One action offers a section at byte 9 with one row. The [model](xref_model_tests.blood) crosses object numbers 0 and 8, first fields 0, 1 and 9, generations 0, 13, 65534, 65535 and 65536, flags f, n and x, and the endings SP LF, SP CR, CR LF and LF LF. Each row is paired with an adjacent trailer, LF, CRLF, a comment containing a decoy trailer or a false keyword before the real one. A leading LF after SP CR makes the row too long. A false keyword must fail even with a later valid trailer. It checks the free-list head rule, live address bounds, generation retirement, line endings and the different meanings of the first field. Only field 1 can be a live address under the local non-linearized policy. The result and input remain visible in each terminal state. There is no release, fairness assumption or subsequent request.

### Names

An atomic `Read` offers `q/` followed by zero through four bytes from `/`, space, `#`, `0`, `2`, `F`, `f` and `x`.
The slash at offset 1 is the opener. There are 4,681 inputs and three decoded capacities (4, 1 and 0).
The bound includes a complete escape beside an ordinary byte or terminator. An escaped slash, space or high byte
must survive, and an escaped zero must fail. The model cuts at the first raw boundary, splits at number signs
and uses a digit table. A separate invariant tracks pending digits byte by byte and checks spelling, capacity,
result and end position. EOF in an incomplete escape differs from a non-hex digit.

The single root leads to 14,043 observations. `Release` preserves the result and drops the request,
giving 872 terminal states with idle loops. No fairness assumption is needed. The input bound and capacities
are exploration choices. The implementation's only size limit is the supplied destination.

### Literal strings

The initial state follows the opening parenthesis. Depths one through three are represented. A fourth level returns a resource error. Three is a model policy, not an ISO nesting limit. The alphabet contains both parentheses, backslash, all five named escape letters, CR, LF, octal digits 0–7 and ordinary byte X. Other ordinary bytes are represented by X. This abstraction does not establish equivalence for every omitted byte.

The model checks the depth change and zero, one or two output bytes of each step. It handles escaped parentheses, escaped backslash, unknown escapes, normalized line endings, continued lines, one to three octal digits and discarded high bits. The first non-octal character after a short escape must still be processed. Only an unescaped outer close succeeds. EOF while open rejects, including after a backslash. The model retains no accumulated string. Use concrete long, binary and deeply nested inputs for memory, encoding and stack behaviour.

### Hexadecimal strings

Each `Read` offers `P<` followed by zero to three bytes from `a`, `F`, `0`, all six PDF whitespace bytes,
`<`, `>` and `%`. Each body appears both alone and followed by `>Q`, with capacities 0, 1 and 2.
Two calls at capacity 2 supply `P` and `P <>` to check absent and misplaced openers.
This gives 2 + 6 × (1 + 12 + 144 + 1,728) = 11,312 calls. The model strips whitespace up to the first
close and pairs digits with right padding. An independent invariant compares the positional base-16 value
with the base-256 result, including its length and exclusive end. It checks dictionary recognition, malformed
input, truncation and the local policy of reporting insufficient space only after syntax succeeds.

The graph has one root, one observation per call and 56 terminal results. `Release` discards the source
and capacity and preserves the value or error. Every path reaches a terminal self-loop in two actions
without fairness. This bound limits the proof only.

### TJ arrays

One atomic offer contains zero through three symbols drawn from two distinct decoded strings, a negative integer, a positive decimal and an invalid object. The source either closes or ends early. Three local (element, byte) budgets are (3, 3), (2, 3) and (3, 1). The root has (1 + 5 + 25 + 125) × 2 × 3 = 936 actions. Each reaches a terminal observation with an idle loop. No fairness assumption is needed.

The model collects bytes, integers and tenths. Its independent invariant checks each input position against the capacities and type rule, then requires closure and compares output cardinality, order, kind and value. Running out of slots precedes inspecting the next object. The bounds describe the proof domain only. [Boundary cases](../specification/tj_tests.blood) and [generated arrays](../fuzz/tj_tests.blood) exercise additional limits and trivia.

### Objects

One atomic action supplies a dictionary beginning with a null entry. Its next key is fresh, repeated or
a number. The second value is an array with a first field from −1, 0 or 7 and a second from −1, 0,
65,535 or 65,536. They are followed by `R`, no keyword or another word. The dictionary is closed or
truncated. Thus 3 × 3 × 4 × 3 × 2 = 216 inputs lead from the root to distinct terminal observations.
Each has one idle loop. Invariants require unique name keys, closure, exact keyword recognition,
preservation of both integers without a marker and the correct fields for a reference. Termination
requires no fairness assumption.

### Operators

Inputs are already separated into name, number, byte string, valid text array, two-byte keyword or EOF. The alphabet includes `BT`, `ET`, `Tf`, `Td`, `Tj`, `TJ`, `tj` and `??`. There are two operand slots, one text-object bit and one font-selected bit. The signature checks independently match raw keyword codes against operand shapes. They cover order, cardinality, type, complete consumption, rejection without partial effects and clean EOF.

This fragment starts outside a text object without a font. It permits `Tf` outside text objects and carries font selection across them. It rejects nested text objects, showing text without a selected font, excess operands, and unknown keywords outside compatibility sections. Other operators, `BX`/`EX`, font resource lookup, graphics-state restoration and array internals are outside this model. Exercise them with focused examples and differential tests.

### Progress

The reader starts with capacity for four bytes. EOF can arrive at any scan point, covering lengths zero through four. A scan may consume a byte directly or use lookahead and dispatch. Invalid input can be skipped or rejected. The initial capacity is conserved between used and unused slots. No pending read may occur with zero remaining capacity. Exhaustion or an explicit rejection must eventually settle the reader, even under adversarial choices.

This is a control-flow policy for future parser code. It cannot prove that a concrete loop returns from a single call. Use timeouts, truncation tests and fuzzing for actual loops, recursion, reference cycles and large inputs.

### Stream boundaries

The dictionary and indirect length are assumed resolved. Encoded length and decoded budget each range independently from zero through three. After `stream`, LF or CRLF is required. A lone CR is invalid. Each payload read advances one encoded byte and produces zero, one, two or four decoded bytes. A final flush uses the same choices. Early EOF, missing keywords and extra separators reject. At most one optional EOL precedes the atomic `endstream` token.

The model checks exact encoded extent, no reads beyond it, preservation of counters on rejection and the decoded cap before releasing any burst. The cap is a local resource policy. Arbitrary bursts include combinations real filters may never produce. This proves neither DEFLATE correctness nor handling of large integer arithmetic, fragmented markers or document-wide budgets. Use independent compressed fixtures, boundary-value tests and fuzzing for those.

### ASCII85 groups

Generate every string of zero through five digits over `!`, `r` and `u`. For prefixes shorter than five,
also offer the prefix followed by `z`. Cross these 485 inputs with budgets 0 through 4 and assume a final
`~>`. The model sums positional weights from the right and rounds the least possible word **up** to the
first multiple of the required binary padding unit. Check accepted words by re-encoding via repeated division.
Check group length, the zero abbreviation, rejection of single digits and embedded `z`, and the local cap.
Release preserves the result. Every path reaches success or rejection and remains terminal without fairness.

## Counterexamples

The tests preserve the complete witness as typed actions. The shorter descriptions below omit `Release` bookkeeping.

| Fault | Reproducing input or execution | Expected violation |
| --- | --- | --- |
| Treat 7F as DEL | Decode(127) | `pdf-bullet` |
| Adapter folds the nonbreaking space | byte 160 | `classify` / `conform.output` |
| Cache `/F` by name alone | Hit, inline resources and category, indirect font, both maps fit | `font-context` |
| Adapter uses the first ID twice | Same transaction, code `41` | `select` / `conform.output` |
| Font model ignores the outside separator | LF inside and LF outside in LF/CRLF mode, both maps fit | `font-flate-boundary` |
| Font adapter drops the opt-in | LF inside and no gap in LF/CRLF mode, both maps fit | `select` / `conform.output` |
| Model discards a used range | Opted-in simple font, sources `41` and `F000` | `font-source-width` |
| Adapter probes `EF` instead of `F0` | Opted-in simple font with unused `F000–FFFF` | `select` / `conform.output` |
| Model merges a padded space with an existing source | Opted-in simple font, `20` and `0020` | `font-source-width` |
| Adapter keeps the range prefix | Opted-in simple font, range `0040`–`0041`, query `0041` | `select` / `conform.output` |
| Repair a composite map | Opted-in Type 0, full two-byte codespace, source `41` | `font-source-width` |
| Adapter forces repair | Strict simple font, full two-byte codespace, source `41` | `select` / `conform.output` |
| Repeat replacement for each show | Ligature, two shows, capacity 2 | `once-per-scope` |
| Adapter discards replacement | Ligature, one show, capacity 2 | `read-text` / `conform.output` |
| Include every clip | Modes 0 and 7 in ReversedChars | `clip-membership` |
| Adapter covers an excluded clip | Modes 0 and 7 in ActualText | `read-text` / `conform.output` |
| Count a glyphless show as painted | Empty literal in mode 0 after a clip | `glyph-presence` |
| Adapter splits a replacement on an adjustment | Mode 7 adjustment between two visible shows | `read-text` / `conform.output` |
| Treat Type 3 as a clip | Modes 7 and 0 in ReversedChars | `type3-paint` |
| Adapter drops covered Type 3 text | Modes 7 and 0 in ActualText | `read-text` / `conform.output` |
| Reverse a whole scope | Split after code 1, two Tj, capacity 4 | `within-string` |
| Adapter ignores ReversedChars | Split after code 1, two Tj, capacity 4 | `read-text` / `conform.output` |
| Ignore a declared Euro | TrueTypeOverride, DB hex, ordinary, capacity 1 | `pdf-macroman` |
| Drop the declared Euro | TrueTypeOverride, DB hex, ordinary, capacity 1 | `read-text` / `conform.output` |
| Swap WASY signs | Wasy, byte 25 decimal, capacity 1 | `tex-face-slot` |
| Drop WASY male | Wasy, byte 26 decimal, capacity 1 | `read-text` / `conform.output` |
| Flip the TS1 inverted interrobang | Implicit, byte 149 decimal, ordinary, capacity 1 | `named-glyph` |
| Drop the TS1 prescription sign | Implicit, byte 147 decimal, ordinary, capacity 1 | `read-text` / `conform.output` |
| Reject a valid TrueType declaration | TrueType MacRoman, 80 hex, ordinary, capacity 0 | `pdf-macroman` |
| Drop the TrueType Ä | TrueType MacRoman, 80 hex, ordinary, capacity 1 | `read-text` / `conform.output` |
| Substitute the modern euro | Named MacRoman, DB hex, ordinary, capacity 1 | `pdf-macroman` |
| Adapter inserts ≠ in a PDF MAC hole | Named MacRoman, AD hex, ordinary, capacity 1 | `read-text` / `conform.output` |
| Ignore a named replacement | Named list, one show, capacity 1 | `once-per-scope` |
| Adapter drops a named replacement | Named list, one show, capacity 2 | `read-text` / `conform.output` |
| Pack stencil bits across rows | Width 9, two rows, three bytes, ordinary | `mask-rows` |
| Adapter loses the show after a mask | Width 9, two rows, four bytes, ordinary | `read-text` / `conform.output` |
| Always use the standard font option | Bare Latin, strict, ordinary, byte 39, capacity 0 | `standard-policy` |
| Ignore the standard font option | Bare Latin, enabled, ordinary, byte 39, capacity 0 | `read-text` / `conform.output` |
| Use Symbol for ZapfDingbats | Zapf, enabled, ordinary, byte 65, capacity 1 | `symbolic-face` |
| Adapter ignores standard symbolic option | Symbol, enabled, ordinary, byte 65, capacity 0 | `read-text` / `conform.output` |
| Strip a subset tag from only the base name | Mismatched names, ordinary extraction | `font-identity` |
| Adapter rejects indirect names | Indirect base name, ordinary extraction | `read-text` / `conform.output` |
| Enable descriptor compatibility unconditionally | Omitted type, strict, direct, byte 65 decimal, capacity 0 | `descriptor-policy` |
| Adapter ignores descriptor compatibility | Omitted type, enabled, direct, byte 65 decimal, capacity 0 | `read-text` / `conform.output` |
| Substitute ordinary space for visible space | Built-in, code 21 hex, capacity 1 | `program-slot` |
| Read Z from a Type 1 comment | Commented, code 21 hex, capacity 1 | `program-slot` |
| Collapse `f_i` to U+FB01 | Type 1 Differences, enabled, ordinary API, code 65, cap 2 | `glyph-sequence` |
| Adapter shortens `f_f_i` to `fi` | Type 1 Differences, enabled, ordinary API, code 66, cap 3 | `read-text` / `conform.output` |
| Add a shaft to a triangle head | Head, decimal 27, capacity 1 | `picture-slot` |
| Adapter swaps lower and upper right arcs | Arc, decimal 33, capacity 1 | `read-text` / `conform.output` |
| Accept a second built-in encoding | TwoEncodings, code 21 hex, capacity 1 | `pfa-declaration` |
| Adapter drops the bbding check | BbCheck, code 21 hex, capacity 1 | `read-text` / `conform.output` |
| Substitute a sine wave for a LASY extension | Lasy, byte 58 decimal, capacity 1 | `tex-face-slot` |
| Adapter drops the dangerous bend | Manfnt, byte 127 decimal, capacity 1 | `read-text` / `conform.output` |
| Guess a Dingbats name in another face | OtherFace, code 21 hex, capacity 1 | `dingbat-identity` |
| Adapter drops the Dingbats slot | Dingbats, code 21 hex, capacity 1 | `read-text` / `conform.output` |
| Adapter drops the commented program | Commented, code 21 hex, capacity 1 | `read-text` / `conform.output` |
| Guess the scalar from a Type 3 name | Type 3, byte 66 decimal, ordinary, capacity 1 | `numeric-name` |
| Adapter inherits a Type 3 base | Type 3, byte 39 decimal, ordinary, capacity 1 | `read-text` / `conform.output` |
| Ignore a changed Cork sibling | Changed sibling, enabled, ordinary, capacity 0 | `cork-evidence` |
| Adapter disables EC Typewriter | Pair, enabled, ordinary, capacity 0 | `read-text` / `conform.output` |
| Ignore one changed TS1 pixel | Bit flip, enabled, ordinary, capacity 0 | `ts1-evidence` |
| Adapter disables TS1 | Exact, enabled, ordinary, capacity 0 | `read-text` / `conform.output` |
| Trust a conflicting PSTricks declaration | Conflict, enabled, ordinary, capacity 0 | `dot-evidence` |
| Adapter drops the PSTricks bullet | Zero advance, enabled, ordinary, capacity 1 | `read-text` / `conform.output` |
| Inherit through an unknown glyph | Implicit base, byte 66 decimal, ordinary, capacity 0 | `override-shadows` |
| Adapter ignores an assigned glyph | Implicit base, byte 65 decimal, ordinary, capacity 1 | `read-text` / `conform.output` |
| Fill embedded map gaps with WinAnsi | Embedded, code 22 hex, capacity 0 | `keep-map-gap` |
| Adapter drops the second scalar | Embedded, code 21 hex, capacity 2 | `read-text` / `conform.output` |
| Search payload for closing word | Direct length 9, plain key, decoy, correct ending, three lookups | `declared-extent` |
| Adapter discards encoded range | Direct length 9, plain key, ordinary bytes, correct ending, three lookups | `load` / `conform.output` |
| Ignore the intermediate limit | ASCII85 then Flate, two filters allowed, both byte caps zero | `intermediate-budget` |
| Reverse filter declarations | Same two-stage request | `decode-chain` / `conform.output` |
| Ignore the ASCII85 output cap | `Decode("z", 0)` | `group-budget` |
| Decoder adapter undercounts written bytes | `Decode("z", 4)` | `decode-group` / `conform.output` |
| CMap model accepts two spaces in registration | BrokenResource, singleton 11, query 10 | `exact-wrapper` |
| CMap adapter ignores the wrapper option | FlatName, singleton 11, query 10 | `read-cmap` / `conform.output` |
| CMap model ignores source width | singleton 11, query 0011 | `width-and-value` |
| CMap adapter drops a leading zero | singleton 11, query 0011 | `read-cmap` / `conform.output` |
| CMap model accepts a mismatched empty block | singleton 11 then empty `bfchar` closed by `endbfrange`, query 10 | `empty-block-policy` |
| CMap adapter overrides strict mode | empty `bfrange` before singleton 11, query 10 | `read-cmap` / `conform.output` |
| Join a split font path | `//type /A.ttc,000-UTF16`, singleton 11, query 10 | `one-font-path` |
| Adapter forces path compatibility | strict `//type/A.ttc,000-UTF16`, singleton 11, query 10 | `read-cmap` / `conform.output` |
| File model rejects a null file specification | Indirect null on page 0, blank last, capacity 1 | `external-data` |
| File adapter ignores an indirect file specification | External file on page 0, blank last, capacity 0 | `read-page` / `conform.output` |
| File model ignores the separator outside the declared length | LF inside, LF outside, LF/CRLF mode, capacity 1 | `one-separator` |
| File adapter also admits bare CR | CR inside, no outside separator, LF/CRLF mode, capacity 1 | `read-page` / `conform.output` |
| Flate model accepts outside CR | CountedEol and flag on, LF inside, CR outside, valid checksum, exact budget | `lf-before-eol` |
| Flate adapter omits the flag | CountedEol and flag on, LF inside and outside, valid checksum, exact budget | `read-flate` / `conform.output` |
| File model resets the output budget | AB on page 0, blank last, capacity 1 | `page-budget` |
| File adapter drops provenance | A on page 0, blank last, capacity 1 | `read-page` / `conform.output` |
| Catalog model drops the array identity | Valid indirect array, original order and inherited fields | `array-origin` |
| Catalog adapter swaps streams | Valid direct array, original order and inherited fields | `read-catalog` / `conform.output` |
| Page model leaks branch rotation to B | Sound tree, only branch rotation present, A first | `nearest-rotation` |
| Walker adapter swaps leaves | Sound tree, no rotations or streams, A first | `walk-pages` / `conform.output` |
| Classifier adapter treats `%` as regular | byte 37 | `classify` / `conform.output` |
| Model sends `<<` to the hex reader | load `<<` | `dictionary-pair` |
| Adapter emits a closing dictionary for `<<` | load `<<`, next | `next-token` / `conform.output` |
| Group model drops first operand | load `7 7 q ` | `all-operands` |
| Group adapter reverses equal-valued operands | load `7 7 q `, next | `next-group` / `conform.output` |
| Model limits Extended to two operands | Extended, bare, three numbers, `cm` | `profile-bound` |
| Adapter forces TextOnly | Extended, bare, zero numbers, `cm` | `read-profile` / `conform.output` |
| Plain model accepts EOF in an unfinished string | opening parenthesis | `closed-at-eof` |
| Plain reader splits a space inside a string | opening parenthesis, space | `mark` / `conform.output` |
| Scanner adapter loses a word before `%` | bytes 1, 37 | `scan` / `conform.output` |
| Model forgets a key after null | repeated key, −1, −1, no keyword, closed | `unique-name` |
| Adapter splits a reference | fresh key, 7, 0, R, closed | `read-object` / `conform.output` |
| Reject the space before the second value | Stream 4, offset 2, boolean tail, request 9 at index 0 | `member-layout` |
| Include that space in the source span | Same input, request 7 at index 1 | `select-member` / `conform.output` |
| Ignore the member identity | Stream 4, members 9 and 7, offsets 0 and 3, boolean tail, two slots, request 7 at index 0 | `member-identity` |
| Adapter measures from the first value | Same stream, request 9 at index 0 | `select-member` / `conform.output` |
| Keep a row beyond the index | size 2, adjacent rows, exact bytes, omitted type and last field, middle value 6 | `xref-size` |
| Adapter counts the omitted row | same size 2 input | `decode-xref` / `conform.output` |
| Revive a deleted member | delete member, generation zero, two hops and two members | `packed-deletion` |
| Adapter selects slot zero | original row, generation zero, two hops and two members | `load-member` / `conform.output` |
| Forget a free origin after replacements | standard head, free 7, two ordinary writes then member, no gap | `packed-origin` |
| Adapter accepts an inherited recycled owner | standard head, free 7, earlier owner, two sparse gaps | `check-origin` / `conform.output` |
| Treat a compressed row as an offset | exact adjacent rows, type 2, stream 6, omitted last field | `xref-location` |
| Adapter drops the object stream index | exact adjacent rows, type 2, stream 6, index 7 | `decode-xref` / `conform.output` |
| Allow a compact link to an absent row | opt-in, widths 1/4/1, object 0, free, next 1, generation 255 | `xref-head` |
| Adapter rewrites 255 to 65535 | opt-in, widths 1/4/1, object 0, free, next 0, generation 255 | `decode-xref` / `conform.output` |
| Reuse a stale generation | request 2 0, live generation 1, valid header, numeric body, complete ending, full window | `undefined-is-null` |
| Shorten the object span | request 2 0, live generation 0, same valid framing | `resolve` / `conform.output` |
| Number model accepts a numeric prefix before `x` | `Read("0000x")` | `complete-number` |
| Cleanup changes real zero to integer zero | `Read("0000.")`, release | `release-preserves-state` |
| Reader adapter collapses a real into an integer | `Read("0000.")` | `read-number` / `conform.output` |
| Model checks only the final list | 0 → 3 → 0, 4 → 0, repair 3 → 4 in the update | `free-history` |
| Model accepts a reusable hidden number | Hybrid enabled, exact budget, reusable member | `hidden-placeholder` |
| Adapter loses the packed row to the old free entry | Hybrid enabled, exact budget, intact file | `load-document` / `conform.output` |
| Adapter rejects a valid inherited list | 0 → 3 → 4 → 0, update omits both rows | `load-document` / `conform.output` |
| Document model revives deleted object 2 | Delete, root 1 0, size 3, backward link, exact budget | `deletion-wins` |
| Document model accepts the compact head by default | Strict, PDF 1.5, next 0, generation 255, exact budgets, valid catalog before stream | `stream-free-head` |
| Adapter ignores the compact opt-in | Opt-in, same file and budgets | `load-document` / `conform.output` |
| Stream model trusts the wrong self-address | PDF 1.5, wrong offset, live root before stream, exact budgets | `stream-identity` |
| Adapter omits the self-entry from the count | PDF 1.5, correct offset and generation, live root before stream, exact budgets | `load-document` / `conform.output` |
| Loader adapter returns the old address of 2 | Replace, root 1 0, size 3, backward link, exact budget | `load-document` / `conform.output` |
| Model permits reuse of a retired generation | object 8, field 1, generation 65535, n, SP LF | `in-use-address` |
| Model splits a 21-byte row | object 0, field 0, generation 65535, f, SP CR then LF | `free-link` |
| Adapter rejects the blank line | object 0, field 0, generation 65535, f, SP LF then LF | `read-xref` / `conform.output` |
| Adapter drops a free link | object 0, field 1, generation 65535, f, SP LF | `read-xref` / `conform.output` |
| Name model accepts NUL | `Read("q/#00", 4)` | `name-no-nul` |
| Name adapter consumes a following slash | `Read("q//", 4)` | `read-name` / `conform.output` |
| Hex model pads on the left | `Read("P<a>Q", 1)` | `hex-place-value` |
| Hex reader adapter consumes an extra byte | `Read("P<>Q", 0)` | `read-hex` / `conform.output` |
| TJ model drops an adjustment | closed literal, literal, negative integer with both budgets 3 | `tj-count` |
| TJ adapter excludes the closing bracket | closed empty array with both budgets 3 | `read-tj` / `conform.output` |
| Comment ends on space | percent, space | `ignore-comment-body` |
| Cleanup resumes a comment | percent, CR, release | `release-preserves-state` |
| Remove the finite-source assumption | repeat NUL and release from the root | liveness, a repeating cycle |
| Cleanup retains the last literal byte | open parenthesis, release | `release-preserves-state` |
| Cleanup loses the selected font | name, number, `Tf`, `BT`, `ET`, release | `release-preserves-state` |
| Cleanup resets the decoded count | length 0, cap 1, LF, flush 1, release | `release-preserves-state` |
| Literal adapter repeats LF after CR | bytes 13, 10 | `decode` / `conform.output` |
| Escaped close ends a string | backslash, right parenthesis | `escaped-depth` |
| Font operand leaks | name, number, `Tf` | `consume-all` |
| Assembler adapter reverses emitted operands | name, number, `Tf` | `assemble` / `conform.output` |
| Model keeps inner font | outer 1, inner 2, two-byte `Tj`, cap 3 | `restore-selection` |
| Adapter merges runs | outer 1, inner 1, two-byte `Tj`, cap 3 | `assemble` / `conform.output` |
| Model joins adjacent one-byte strings | outer 1, inner 3, split `TJ`, cap 0 | `complete-per-string` |
| Adapter shortens a two-byte code | outer 1, inner 3, two-byte `Tj`, cap 2 | `assemble` / `conform.output` |
| Model turns adjustments into spaces | two adjustments, scalar budget 0 | `exact-order` |
| Adapter loses the second font | adjustment then OtherFont, scalar budget 1 | `extract` / `conform.output` |
| Saved font leaks on restore | `q`, name, number, `Tf` (invariant probes `Q`) | `restore-font` |
| Model retains the font across `gs` | name, number, `Tf`, name (invariant probes `gs`) | `external-font` |
| Adapter drops the named graphics state | name, `gs` | `graphics-step` / `conform.output` |
| Allow shading inside text | `BT`, name (invariant probes `sh`) | `shading-scope` |
| Drop shading output | name, `sh` | `graphics-step` / `conform.output` |
| Ignore shading visibility | clip, mode 0, `sh` under ReversedChars | `glyph-presence` |
| Reverse a clip alongside shading | clip, mode 0, `sh` under ReversedChars | `read-text` / `conform.output` |
| Accept EOF in a compatibility section | `BX` | `compat-eof` |
| Drop a show inside a compatibility section | `BX BT (A) Tj` | `compat-step` / `conform.output` |
| Accept EOF with an open mark | `BMC` | `marked-eof` |
| Drop an inline begin event | inline `BDC` | `marked-step` / `conform.output` |
| Reject a bare stroke | initial state (invariant probes `S`) | `stroke-scope` |
| Emit a discard for a stroke | `S` | `path-step` / `conform.output` |
| Accept EOF with a pending even-odd clip | two numbers, `m W*` | `path-eof` |
| Permit an empty close and paint | Enable (invariant probes `s`) | `empty-close` |
| End construction on a colour change | Enable, two numbers, `m`, three numbers (probe `rg`) | `style-preserves-path` |
| End a leading clip without geometry | Enable, `W` (probe `n`) | `discard-scope` |
| Drop an empty fill and stroke | Enable, `B` | `path-step` / `conform.output` |
| Drop a leading clip | Enable, `W` | `path-step` / `conform.output` |
| Drop a colour change during construction | Enable, two numbers, `m`, three numbers, `rg` | `path-step` / `conform.output` |
| Swap rectangle dimensions | four numbers, `re` | `path-step` / `conform.output` |
| Seventh number overlaps the sixth | seven numbers | `graphics-step` / `conform.output` |
| Matrix translation spans reversed | six numbers, `cm` | `graphics-step` / `conform.output` |
| Model accepts CMYK without black | three numbers (invariant probes `k`) | `colour-components` |
| Adapter exchanges yellow and black | four numbers, `k` | `graphics-step` / `conform.output` |
| Adapter selects stroke instead of fill | three numbers, `rg` | `graphics-step` / `conform.output` |
| Inherited image leaks into the local scope | local resources, inline category, bound name, budget 4 | `xobject-scope` |
| Adapter includes the closing marker | inherited resources, inline category, bound name, budget 4 | `resolve-xobject` / `conform.output` |
| Second form invocation suppressed | nested form, twice, budget 4 | `invoke-each-occurrence` |
| Form adjustment counts as a glyph | local reversal, empty final string | `form-show-membership` |
| Adapter splits coverage at an empty form show | caller replacement, empty final string | `execute-do` / `conform.output` |
| Form font leaks into the caller | nested form, once, budget 2 | `execute-do` / `conform.output` |
| Keep the current fill space on restore | `q /DeviceRGB cs`, then check `Q` | `restore-spaces` |
| Emit a stroking selection for a nonstroking word | `/DeviceGray cs` | `colour-step` / `conform.output` |
| Last invalid byte retried forever | three consumed bytes, invalid byte, then repeat skip | liveness, a repeating cycle |
| Optional EOL counted as payload | length 0, cap 0, LF, flush 0, optional EOL | `encoded-boundary` |
| Flush bypasses the decoded budget | length 0, cap 0, LF, flush 1 | `output-cap` |
| Adapter grants Flate one extra byte | LF, direct marker, one X, cap 0 | `read-stream` / `conform.output` |
| One extra output byte allowed | length 1, cap 0, LF, read producing 1 | `output-cap` |

For each of the 256 bytes the adapter flips every nonempty subset of the three result bits. All 1,792 incorrect outputs must cause `classify` / `conform.output` on the affected byte. The named percent fault is one of these cases. A separate 100-state lexical walk must stop at the state limit and the liveness check must reject that incomplete graph.

On a new failure, keep the action list, model revision and failure identity. For a liveness failure keep both the path into the cycle and the cycle. Rerun that model by name. Exhaustive graph witnesses are deterministic paths, distinct from the replay tokens for randomized Tape tests.

## Adding implementation proofs

When the corresponding Blood parser component exists, add a **separate** test for its real state transitions.

1. Implement [`verify.Sut`, `verify.Snapshot` and `verify.Named`](https://github.com/anomalyco/blood/blob/v0.0.28/pkg/verify/conform.blood). Start at the same single root. Preserve all concrete state needed to resume, including buffered input. Project concrete state to the documented abstraction.
2. Run the real component on the offered actions. Keep the most recent output separate from snapshot identity and overwrite it on every accepted action. Map observation-only steps explicitly. Modelled error states are observable outcomes. Reserve `Refused` for genuinely illegal actions.
3. Use `Spec.try_refine_out` with an exhausted exact graph and assert the result with `assert_proved()`. Check each output and the projected successor. Start with zero stutter. Justify any extra retries. Include a deliberately incorrect adapter and require its specific output or state violation.
4. Report the input domain, projection, assumptions, concrete coverage and any nonterminating call risks separately. The library caps concrete realizations at 64 per abstract state and `max(16 × states, 4096)` overall. A budget failure is inconclusive. Split the domain or improve the abstraction and retain concrete tests.

Finite exploration does not establish an unbounded theorem about arbitrary file sizes or recursive structures. A general result would need a separate inductive proof. No model here imports or simulates a future parser as a substitute for refinement.
