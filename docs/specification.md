# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2, 7.3.3–5, [plain tokens](#plain-tokens) | [Greeting, adjacent delimiters, binary separators and rejected inputs](../tests/specification/plain_tests.blood) | Plain token grammar | [Transition and EOF checks](../tests/verification/plain_refinement_tests.blood) |
| 7.2.2–3 Token boundaries and comments | [Separators, adjacency, binary data, literal handoff, truncation](../tests/specification/boundary_tests.blood) | Lexical boundaries | [Proved for the scanner step](../tests/verification/README.md#scanner-refinement). [Replays and fuzzing](../tests/fuzz/boundary_tests.blood) check ranges. |
| 7.2–3, 7.8.2 [Content tokens](#content-tokens) | [Spans, values, errors and EOF](../tests/specification/content_tests.blood) | [Bounded token sequences](../tests/verification/content_model_tests.blood) | [Dispatch through reader handoff](../tests/verification/README.md#content-token-refinement) |
| 7.8.2, 9.4 [Content pipeline](#content-pipeline) | [Owned values, groups and failures](../tests/specification/pipeline_tests.blood), [real reader integration](../tests/integration/pipeline_tests.blood.in) | [Numeric operand grouping](../tests/verification/pipeline_model_tests.blood) | [Grouping through EOF or rejection](../tests/verification/README.md#pipeline-refinement) |
| 7.3.3 Numbers | [All eleven ISO spellings, limits and failures](../tests/specification/number_tests.blood) | [Complete tokens up to five bytes over six symbols](../tests/verification/number_tests.blood) | [9,331 calls](../tests/verification/number_refinement_tests.blood) |
| 7.3.4.2 Literal strings | Nested, escaped, continued, octal, [unescaped CRLF](../tests/specification/literal_tests.blood), operator as data | Literal strings | Pending |
| 7.3.4.3 Hex strings | Odd trailing nibble | Outside current models | Pending |
| 7.3.5 Names | Escaped character in a font name | Only an operand category | Pending |
| 7.3.6 Arrays | Mixed `TJ` elements | Prevalidated array only | Pending |
| 7.3.8 Streams | Pinned lengths, filters and encoded bytes in two one-page files | Encoded extent and decoded budget | Pending |
| 7.4.4 FlateDecode | Exact limit, checksum failure, [all one-byte replacements and limits 0–64](../tests/fuzz/exhaustive.py) on one stream | Abstract output bursts only | Pending |
| 7.8.2, 9.3–4 Instructions | Ordered page operators and typed operands | Six operator spellings, ordering, text scope | Pending |
| 7.2, 7.8.2 Reader control | Recovery policy belongs to Visceral | Finite progress graph | Pending |

The [model notes](../tests/verification/README.md) define the exact domains, limitations and witnesses. File-level cross-reference parsing, object resolution, font interpretation and rendering remain outside this suite.

## Byte classification

The [lexer](../src/byte_class.blood) accepts one unsigned byte at a time. Exactly one predicate is true.

| Predicate | Bytes | Count |
| --- | --- | ---: |
| `is_whitespace` | NUL, tab, LF, form feed, CR, space | 6 |
| `is_delimiter` | `( ) < > [ ] { } / %` | 10 |
| `is_regular` | All others, including vertical tab and bytes 0x80–0xff | 240 |

Context determines what the byte means. For example, `%` starts a comment in outer syntax and is data inside `(50%)`. The predicates classify the byte alone.

## Plain tokens

The [plain scanner](../src/plain.blood) accepts a restricted grammar for uncompressed content that has already been located. It emits one mark per input byte. The marks preserve source ranges without copying or interpreting values.

| Mark | Meaning |
| --- | --- |
| `w` | Start of an ASCII letter sequence, such as `BT`. No operator lookup occurs. |
| `n` | Slash starting a name containing zero or more ASCII letters or digits. |
| `i` | Start of an unsigned sequence of decimal digits. No integer conversion or range check occurs. |
| `s` | Opening parenthesis of a literal string containing printable ASCII except parentheses and backslash. |
| `+` | Continuation of a token, including spaces in strings and the closing parenthesis. |
| Space | One of the six PDF whitespace bytes outside a string. |

An opening parenthesis or slash can follow another token without whitespace. A closing parenthesis ends the string immediately.
Mixed regular runs like `1a`, comments, escapes, nesting, arrays, signed numbers and decimals are outside this grammar.
`scan_plain` returns false on unsupported input, an unterminated string or a short output buffer. Discard all marks on failure.
Rejection here makes no claim about validity under the full PDF standard.

The [finite proof](../tests/verification/README.md#plain-token-refinement) checks each byte transition and EOF decision.
The [mutation test](../tests/fuzz/plain_tests.blood) also exercises truncation, output bounds and untouched guard bytes.

## Token boundaries and comments

Call [`visceral.lexer.next_boundary(input, mut at)`](../src/boundaries.blood) at an outer syntax boundary in a decoded content stream. Start at zero. Each successful call advances to the exclusive end of a nonempty range in the original input. A `Word` spans consecutive regular bytes. A `Delimiter` spans one byte. For `BT/F1` the ranges are `BT [0,2)`, `/ [2,3)` and `F1 [3,5)`. The grammar can assemble names and paired delimiters later.

The scanner skips the six whitespace bytes and comments. In `q%ignore this\rQ`, the percent sign ends `q` and starts a comment. The CR ends it. The two words occupy `[0,1)` and `[14,15)`. LF and CRLF also separate the words. At EOF a final word is returned once and an unfinished comment is discarded. Empty input and repeated calls at EOF return `.None` with the cursor at the input length. The slice end is final, even for a truncated slice.

The caller must take over after an opening parenthesis and resume after the matching close. Otherwise an outer scan would treat the percent sign in `(50% off)` as a comment. Do not run this scanner over arbitrary file, image, stream or string data. It does not validate objects, decode literals or interpret operators.

The three new [synthetic fragments](../tests/specification/content.json) (`comment-touching-word`, `comment-at-eof` and `two-percent-signs`) were written for Visceral and may be redistributed with the project. [The Play example](../examples/boundaries.blood) records the real scanner ranges for the last fragment, checks the known literal bytes and advances the caller past them. It runs independently of [the playground](../playground/README.md).

To check playback offline with Chrome installed, run `make boundary-demo` and then `uv run --no-project --with playwright==1.66.1 python examples/test_boundaries.py`. The browser check is separate from CI.

## Content tokens

Call [`visceral.content.next_token(input, mut at, mut scratch, reader)`](../src/content.blood)
on a complete decoded content stream, starting at zero. The scanner skips outer whitespace and comments.
A token covers `input[start..end]` in the original stream and advances `at` to `end`.
EOF returns `.None` with `at == input.len()`, including after trailing comments and on repeated calls.
A failure leaves the supplied cursor unchanged. `Error.at` identifies the offending opener or word after trivia,
or the supplied cursor if it exceeds the length. Stop on error. A caller may retry with a reader or more space.

| Syntax | Result |
| --- | --- |
| Word starting with an ASCII digit, sign or period | Entire word must pass the [exact number reader](#numeric-objects). Malformed and out-of-range results stay distinct. |
| `true`, `false`, `null` | Boolean or null, case-sensitive |
| `[`, `]`, `<<`, `>>` | Individual opening or closing tokens, without nesting checks |
| `/`, `(`, single `<` | Reader request at the opener for a name, literal or hexadecimal string |
| `)`, single `>`, `{`, `}` | Unexpected delimiter |
| `BI`, `ID`, `EI`, `stream` | Unsupported inline image or stream. Never resume by scanning its payload. |
| Other regular word | Operator candidate with its exact source spelling |

The numeric prefix rule and binary stop policy are local choices. This layer does no operator lookup,
operand assembly, stream extraction, font decoding or recovery. Use `scan_plain` for the restricted race.

**Reader contract.** Implement `visceral.content.Reader` to decode one object from the original input.
The reader owns the syntax and exact extent. The tokenizer checks progress, bounds, closing delimiters
and scratch capacity. Only `Bytes(format, written)` makes `scratch[0..written]` valid. Copy bytes you need
before the next call. Discard scratch on failure, including on a short buffer. An empty value needs no space.
The built-in `Pending {}` returns `Reader(format, Unavailable)`. Default reader wiring awaits the three readers on main.

For `[(A) -120 <42>] TJ` with readers, the tokens are `[ [0,1)`, literal `41 [1,4)`,
integer `-120 [5,9)`, hex string `42 [10,14)`, `] [14,15)` and operator `TJ [16,18)`.
The string values here are decoded bytes in hexadecimal. With `Pending {}` the second call stops at byte 1.

CI uses [scripted reader responses](../tests/specification/content_reader_tests.blood) for the 17 original
synthetic fragments. To repeat the separate native integration with the pinned commits available locally,
run `python3 tests/integration/content_readers.py`. The [runner](../tests/integration/content_readers.py)
uses `git show` in a temporary package and substitutes [real reader adapters](../tests/integration/content_readers.blood.in)
for the test double. It also exercises malformed and truncated objects, byte limits, binary data and scratch reuse.
The extra test fragments are original synthetic examples redistributable with Visceral.

## Content pipeline

ISO 32000-1 §§7.8.2 and 9.4.1–3 put each instruction's operands immediately before its word.
[`visceral.pipeline.next_group`](../src/pipeline.blood) reads this sequence from one complete
decoded source. It returns the word's range and the typed operands in order. The word is still a
candidate. [`read`](../src/pipeline.blood) calls the supplied operator reader once per group, in
order, and checks completion after trailing whitespace and comments. Only success returns instructions.

- All ranges are half-open offsets into the decoded bytes. Keep that input for original spellings.
  Names omit the slash in their value. Both string forms carry raw bytes. A text array retains every
  string and exact numeric adjustment, each with its own source range.
- Provide a byte reader, scratch storage and an operand limit. The optional array callback owns
  validation from `[` through `]`. The pipeline checks its end and element ranges before committing.
  Each byte object is copied before scratch is reused. The text array adapter needs room for the sum
  of the array's string bytes. The result uses memory proportional to the decoded input.
- Stop on error. A failed group leaves its input cursor unchanged. Syntax errors identify the bad
  token, the array opener for an array failure, or decoded EOF for dangling operands. Operator errors
  carry the word range. An unfinished operator state reports the decoded length. Discard scratch.
  Clean EOF advances to the input length and repeats there.
- The isolated text adapter calls `instructions.step` and `complete` with a two-operand limit.
  It supports `BT ET Tf Td Tj TJ`. Other words fail. No compatibility handling, text layout,
  character mapping, resource lookup, stream concatenation, object or page resolution runs here.

For `BT 12 -.5 Td%up\r3 4 Td ET` (actual CR), the word ranges are [0,2), [10,12), [20,22) and
[23,25). The two moves receive (12, −0.5) and (3, 4). EOF is 25. In `pipeline-shows`, the name
`/R#32` becomes bytes 52 32 in hex. The two shows yield 78 and 4c. The array [23,44) holds byte
61, adjustment −20, byte 42, adjustment 3.5 and byte 29. `TJ` occupies [44,46). The final comment
takes EOF to 52. Both fragments and the generated cases are original and redistributable with Visceral.

### Running the adapters

CI on the tokenizer base checks [grouping, refusal and completion](../tests/specification/pipeline_tests.blood),
[scratch lifetime](../tests/specification/pipeline_bytes_tests.blood) using the tokenizer's scripted examples,
[generated groups](../tests/fuzz/pipeline_tests.blood), [bounded refinement](../tests/verification/pipeline_refinement_tests.blood)
and the independent pypdf examples. It needs no sibling checkout. To run the remaining checks locally
with the pinned compiler and Git objects, use the following from the repository root.

```sh
git fetch origin refs/pull/11/head refs/pull/12/head refs/pull/13/head refs/pull/14/head refs/pull/15/head refs/pull/16/head refs/pull/18/head
python3 tests/integration/pipeline.py
```

The [runner](../tests/integration/pipeline.py) exports seven pinned source files into a temporary
package and adds the [object](../tests/integration/objects.blood.in) and [page content](../tests/integration/page_content.blood.in)
adapters. The [native cases](../tests/integration/pipeline_tests.blood.in) use resolved offsets, lengths
and filters for both synthetic PDFs. `read_stream` retains the bounded stream's encoded file range,
next position and decoded bytes. It accepts unfiltered content or default Flate. A separate case
passes the bounded raw range through ASCII85 and zlib with explicit output limits before calling
`decoded`. General filter lists remain pending. When the readers land on this base, the adapters
can move into the normal package and the native cases into CI.

## Numeric objects

Pass exactly one word to [`visceral.numbers.read`](../src/number.blood). The caller owns the half-open byte span and decides how to advance on success or failure. This reader has no cursor and cannot see the bytes outside its slice.

```text
offset     0  1  2  3  4  5  6  7  8  9
input      4  .     -  .  0  0  2     c
                    └───────────┘
input[3..8]         -.002  →  Real  −2 × 10⁻³
```

After an optional sign, there must be at least one ASCII digit. One period may appear before, between or after the digits. It makes the number a real, even in `4.`.

Run `make number-demo` to replay the [Blood example](../examples/numbers.blood) in `.reports/numbers.html`. It calls the scanner and passes each word directly to the number reader. The five words are a synthetic exercise, including a deliberate error. They may be redistributed with the project.

| Token | Result | Exact value |
| --- | --- | --- |
| `4` | Integer | 4 |
| `4.` | Real | 4 × 10⁰ |
| `-.002` | Real | −2 × 10⁻³ |
| `+120.00` | Real | 12 × 10¹ |
| `4.x` | Malformed | No value |

```sh
blood --frozen test --engine native --show-output -k 'number kinds side by side'
```

The optional [offline Chrome check](../examples/test_numbers.py) runs separately from CI. After `make number-demo`, use `uv run --no-project --with playwright==1.66.1 python examples/test_numbers.py`.

**Limits.** Section 7.3.3 permits implementation limits. Annex C, Table C.1 gives typical values for 32-bit systems. Visceral uses a signed 64-bit integer or an exact decimal `coefficient × 10^exponent`. For a real, remove trailing coefficient zeroes before applying the signed 64-bit coefficient and signed 8-bit exponent limits (−128 through 127). Real zero is always `(0, 0)`. Integer zero is `0`. This representation loses spelling, including a minus sign on zero. Keep the original span if you need it.

`Error.Malformed` covers an empty token, missing digits, extra punctuation, embedded whitespace, radix and exponential syntax, and any other invalid byte. Syntax takes precedence over range, including for a very long numeric prefix. `Error.OutOfRange` means the complete spelling is legal but its exact normalised value does not fit. The reader uses linear time and constant extra space. It never rounds, wraps or substitutes zero on underflow.

## Reference checks

The [reference suite](../tests/differential/reference.py) checks 19 streams. Eighteen agree with pypdf 6.21.4. One deliberately records a difference. In `unescaped-crlf`, the input contains X, an actual CRLF and Y inside parentheses. Section 7.3.4.2 requires `580a59`. pypdf produces `580d0a59`. Both byte sequences, the input, the clause and the library version are pinned. If either result changes, review the rule and update the test explicitly. The [concrete model replay](../tests/specification/literal_tests.blood) checks the ISO answer separately.

The `numeric-objects` stream is a hand-written synthetic drawing fragment using the numeric spellings from §7.3.3 examples 1 and 2. It contains no copied PDF pages or assets and may be redistributed with the tests. The JSON comparison distinguishes `4.0` from `4`. The [Blood cases](../tests/specification/number_tests.blood) separately check precision and range beyond this example, all 256 possible bytes before and after `7`, and the two example formats that §7.3.3 excludes. [Generated cases](../tests/fuzz/number_tests.blood) vary the sign, decimal point and zero padding, append a forbidden suffix and probe both signed limits with 19 and 20 digits.

The [ISO table check](../tests/specification/iso_tables.py) reads the published decimal and hexadecimal columns and delimiter glyphs. The reference job compares these columns to the reviewed table values. The Blood job compares the exact data used by both native and VM tests to the same values. Run both with `make iso-tables PYTHON=.venv/bin/python`. The standard stays outside Git and CI artifacts.

The [Flate check](../tests/fuzz/exhaustive.py) compares 52 positions × 256 replacement values × 65 output budgets against Python zlib. This includes replacements equal to the original byte. For valid streams it checks all output bytes and the exact budget error. For damaged streams a decoder may reach the limit before finding the damage. Such an input must still be rejected. This finite check complements the randomized VM test.

## Adding a concrete case

For each new fixture, document its origin and redistribution rights. For a parser change, follow the [feature development workflow](feature-development.md).

Edit [content.json](../tests/specification/content.json). Give each case a unique ID, a clause number, a stream fragment and the expected instruction sequence. Register its ID, clause and raw input in `REQUIRED_CASES` in the reference runner so deleting or replacing an example fails CI. Fragments can isolate one operator without the surrounding page state. The formal operator model separately checks where instructions are legal.

Each instruction is an operator followed by an array of operands. Names retain their leading slash. Strings use lowercase hexadecimal byte values because a font may map the same byte to different characters. The input field uses Latin-1 as a one-to-one mapping from JSON code points to bytes. No font decoding occurs here.

```json
{
  "id": "operator-in-string",
  "clause": "7.3.4.2",
  "stream": "(ET) Tj",
  "expect": [["Tj", [{"bytes": "4554"}]]]
}
```

Use the [reference runner](../tests/differential/reference.py) to compare the hand-written answer with pypdf. For a disagreement, check the clause and raw input. Record [both results and the rule that resolves the difference](#reference-checks).

For file-level examples, put a synthetic one-page PDF in [fixtures/synthetic](../fixtures/synthetic/) and name it in the case's `pdfs` list. Record the expected dictionary, encoded bytes and file digest in `REQUIRED_PDFS`. The current checks target the two known layouts of object 5 in the hello fixtures. Extend the file-to-case mapping and layout checks when adding another document. The suite also checks the decoded stream. The [Blood tests](../tests/specification/stream_tests.blood) also pin the known 44-byte payload and its independently compressed form.
