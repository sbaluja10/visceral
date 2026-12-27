# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2, 7.3.3–5, [plain tokens](#plain-tokens) | [Greeting, adjacent delimiters, binary separators and rejected inputs](../tests/specification/plain_tests.blood) | Plain token grammar | [Transition and EOF checks](../tests/verification/plain_refinement_tests.blood) |
| 7.2.2–3 Token boundaries and comments | [Separators, adjacency, binary data, literal handoff, truncation](../tests/specification/boundary_tests.blood) | Lexical boundaries | [Proved for the scanner step](../tests/verification/README.md#scanner-refinement). [Replays and fuzzing](../tests/fuzz/boundary_tests.blood) check ranges. |
| 7.2–3, 7.8.2 [Content tokens](#content-tokens) | [Spans, values, errors and EOF](../tests/specification/content_tests.blood) | [Bounded token sequences](../tests/verification/content_model_tests.blood) | [Dispatch through reader handoff](../tests/verification/README.md#content-token-refinement) |
| 7.3.3 Numbers | [All eleven ISO spellings, limits and failures](../tests/specification/number_tests.blood) | [Complete tokens up to five bytes over six symbols](../tests/verification/number_tests.blood) | [9,331 calls](../tests/verification/number_refinement_tests.blood) |
| 7.3.4.2 Literal strings | [Nested, escaped, binary, CRLF, continued and octal](../tests/specification/literal_tests.blood) | [Literal strings](../tests/verification/README.md#literal-strings) | [Byte and EOF transitions at depths 1–3](../tests/verification/README.md#literal-refinement) |
| 7.3.4.3 [Hexadecimal strings](#hexadecimal-strings) | [Odd digit, whitespace, binary data, offsets and errors](../tests/specification/hex_string_tests.blood) | [Bodies up to three bytes](../tests/verification/hex_string_tests.blood) | [11,312 calls](../tests/verification/hex_string_refinement_tests.blood) |
| 7.3.5 [Names](#name-objects) | [Font escapes, boundaries, all byte values and errors](../tests/specification/name_tests.blood) | [Up to four bytes after the slash, three capacities](../tests/verification/name_tests.blood) | [14,043 calls](../tests/verification/name_refinement_tests.blood) |
| 7.3.6, 9.4.3 [TJ arrays](#tj-arrays) | [Order, spans, precision, failures and capacity](../tests/specification/tj_tests.blood) | [Up to three elements](../tests/verification/tj_model_tests.blood) | [936 calls with supplied strings](../tests/verification/README.md#tj-array-refinement) |
| 7.3.8 [Streams](#bounded-streams) | [Two files, binary data, offsets and malformed framing](../tests/specification/stream_tests.blood) | Encoded extent and decoded budget | [576 complete calls](../tests/verification/README.md#stream-refinement) |
| 7.4.4 FlateDecode | Exact limit, checksum failure, [all one-byte replacements and limits 0–64](../tests/fuzz/exhaustive.py) on one stream | Abstract output bursts only | [Four short zlib members](../tests/verification/stream_refinement_tests.blood), no DEFLATE proof |
| 7.5.4–6 [Classic cross-reference sections](#classic-cross-reference-sections) | [Tables, tails, revisions, limits and errors](../tests/specification/xref_tests.blood) | [One-row sections](../tests/verification/xref_model_tests.blood) | [360 supplied-offset reads](../tests/verification/xref_refinement_tests.blood) |
| 7.8.2, 9.3–4 [Text instructions](#text-instructions) | [Greeting, mixed array, rejection and EOF](../tests/specification/instruction_tests.blood) | Six operator spellings, ordering, text scope | [Typed steps and EOF](../tests/verification/README.md#instruction-refinement) |
| 7.2, 7.8.2 Reader control | Recovery policy belongs to Visceral | Finite progress graph | Pending |

The [model notes](../tests/verification/README.md) define the exact domains, limitations and witnesses. Revision merging, object resolution, font interpretation and rendering remain outside this suite.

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

Call [`visceral.lexer.next_boundary(input, mut at)`](../src/boundaries.blood) at an outer syntax boundary in a decoded content stream. Start at zero. Each successful call advances to the exclusive end of a nonempty range in the original input. A `Word` spans consecutive regular bytes. A `Delimiter` spans one byte. For `BT/F1` the ranges are `BT [0,2)`, `/ [2,3)` and `F1 [3,5)`. The [content tokenizer](#content-tokens) uses these boundaries to recognize names and paired delimiters.

The scanner skips the six whitespace bytes and comments. In `q%ignore this\rQ`, the percent sign ends `q` and starts a comment. The CR ends it. The two words occupy `[0,1)` and `[14,15)`. LF and CRLF also separate the words. At EOF a final word is returned once and an unfinished comment is discarded. Empty input and repeated calls at EOF return `.None` with the cursor at the input length. The slice end is final, even for a truncated slice.

The caller must take over after an opening parenthesis and resume after the matching close. Otherwise an outer scan would treat the percent sign in `(50% off)` as a comment. Do not run this scanner over arbitrary file, image, stream or string data. It does not validate objects, decode literals or interpret operators.

The three new [synthetic fragments](../tests/specification/content.json) (`comment-touching-word`, `comment-at-eof` and `two-percent-signs`) were written for Visceral and may be redistributed with the project. [The Play example](../examples/boundaries.blood) records the real scanner ranges for the last fragment, decodes the literal and resumes scanning at the returned offset. It runs independently of [the playground](../playground/README.md).

To check playback offline with Chrome installed, run `make boundary-demo` and then `uv run --no-project --with playwright==1.66.1 python examples/test_boundaries.py`. The browser check is separate from CI.

## Literal strings

Pass the opening parenthesis offset to [`visceral.literals.read(input, start, mut output)`](../src/literal.blood).
When [the scanner](#token-boundaries-and-comments) returns `(`, use the delimiter’s `start`. On success,
`output[0..written]` contains the raw decoded bytes. Resume at `end`, the exclusive absolute source offset.
In `BT(a(b)c)Tj` the call at 2 writes `a(b)c` and returns 9, the position of `T`. No font decoding occurs.

Unescaped inner parentheses balance and remain data. Backslash quotes parentheses and backslash,
maps `\n \r \t \b \f` according to Table 3 and otherwise leaves an unknown escaped byte unchanged.
An octal escape consumes one to three digits and keeps the low eight bits. Thus `\7778` gives `ff 38`.
CR, LF and CRLF each become one LF, or disappear after a backslash.

| Failure | First condition encountered |
| --- | --- |
| `Malformed` | The offset is outside the slice or the byte there is not `(`. No trivia is skipped. |
| `Unfinished` | The input ends before the matching close, including during an escape. |
| `OutputTooSmall` | The next decoded byte would exceed the supplied buffer. |

Discard the result on failure. The reader clears any prefix it wrote. It uses a single pass and constant
extra space. The nesting counter is a `u64`, so a single input slice cannot overflow it. The
[finite model](../tests/verification/README.md#literal-refinement) sets a separate depth limit of three.

For fragmented input, initialize `visceral.literals.State {}` after consuming the opener.
Call `step(mut state, .Some(b))` for each additional byte, appending `prefix` then `byte` when present.
A short octal escape followed by an ordinary byte can produce both. Keep the state at a chunk boundary.
Only final EOF uses `.None`. Stop on `Closed` and discard accumulated bytes on `Unfinished` or `TooDeep`.
The [split tests](../tests/specification/literal_tests.blood) and [generated strings](../tests/fuzz/literal_tests.blood)
exercise the caller and buffer contract separately from the step proof.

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
The built-in `Pending {}` returns `Reader(format, Unavailable)`. Supply a `Reader` adapter to call the name and string readers.

For `[(A) -120 <42>] TJ` with readers, the tokens are `[ [0,1)`, literal `41 [1,4)`,
integer `-120 [5,9)`, hex string `42 [10,14)`, `] [14,15)` and operator `TJ [16,18)`.
The string values here are decoded bytes in hexadecimal. With `Pending {}` the second call stops at byte 1.

CI uses [scripted reader responses](../tests/specification/content_reader_tests.blood) for the 17 existing
synthetic fragments. To repeat the separate native integration with the pinned commits available locally,
run `python3 tests/integration/content_readers.py`. The [runner](../tests/integration/content_readers.py)
uses `git show` in a temporary package and substitutes [real reader adapters](../tests/integration/content_readers.blood.in)
for the test double. It also exercises malformed and truncated objects, byte limits, binary data and scratch reuse.
The extra test fragments are original synthetic examples redistributable with Visceral.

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

## Name objects

Pass the absolute offset of a slash to [`visceral.names.read(input, start, mut output)`](../src/name.blood).
For example, the [`escaped-font-name` fragment](../tests/specification/content.json) begins with `/F#31 18 Tf`.
The reader writes `46 31` (F1) and returns `end = 5`, `written = 2`. Resume scanning at the space at byte 5.
The reference suite spells this name `/F1` to identify the operand type. The slash is syntax.

The first raw whitespace or delimiter ends the name and stays available to the caller. EOF also ends a complete name.
A lone slash gives zero bytes. `/F2+0` gives four. Each `#` requires two ASCII hex digits, in either case.
Decode exactly once, so `/#2320` gives the three bytes `#20`. Escaped separators such as `#2F` and `#20`
are data. Regular high bytes pass through unchanged. There is no character set conversion.

| Error | Condition |
| --- | --- |
| `Malformed` | Missing slash at the supplied offset, including an out-of-range start, a non-hex digit (even a separator), or forbidden `#00`. A raw NUL is whitespace. |
| `Unfinished` | EOF immediately after `#` or the first valid hex digit. |
| `OutputTooSmall` | A valid name exceeds the caller's decoded-byte capacity. |

The reader checks the spelling and counts decoded bytes before writing. Every error leaves the destination unchanged.
Capacity sets the implementation limit in decoded bytes. The two passes use linear time and constant extra space.
The [generated tests](../tests/fuzz/name_tests.blood) round-trip binary names, vary the destination and damage the last escape.
The restricted plain scanner and operator model keep their existing grammars.

## Hexadecimal strings

Pass the absolute offset of `<` to [`visceral.hex_strings.read(input, start, mut output)`](../src/hex_strings.blood).
It returns the exclusive absolute `end` just after the first `>` and the number of bytes `written`.
The caller supplies the opening delimiter and resumes at `end`. The plain tokenizer and outer scanner are unchanged.

The [`odd-hex-digit-padded-on-right` example](../tests/specification/content.json) uses `<41 4> Tj`.
At offset 0 the reader writes `41 40`, returns `end = 6` and leaves the space and `Tj` for the caller.
Digits are ASCII, in either case. The six [PDF whitespace bytes](#byte-classification) can occur anywhere between the brackets.
A final unpaired digit becomes the high half of a byte with a zero low half. Empty strings and arbitrary binary results are valid.

| Error | Meaning |
| --- | --- |
| `Malformed` | Offset out of bounds, wrong opener or invalid body byte, including percent and vertical tab |
| `Dictionary` | The two bytes at the opener are `<<` |
| `Unfinished` | Input ended after a valid prefix without a closing bracket |
| `OutputTooSmall` | A valid string needs more room than the caller supplied |

The reader validates syntax and counts digits before writing. On error the output stays unchanged.
It uses linear time and constant extra space. [Fuzz cases](../tests/fuzz/hex_string_tests.blood) start with binary values,
vary their spellings and check offsets, truncation, bad bytes and output bounds.

## Bounded streams

Pass the byte offset of the **s** in a known `stream` keyword, the resolved encoded `/Length`, filter and decoded byte budget to [the reader](../src/streams.blood).
For object 5 in [hello-flate.pdf](../fixtures/synthetic/hello-flate.pdf) the call is

```blood
let stream = visceral.streams.read(pdf, 393, 52, .FlateDecode, 44)?
```

The encoded bytes occupy `[stream.start, stream.end)`, here `[400,452)`. `stream.decoded` owns 44 bytes.
`stream.next` is 462, just after `endstream`. The caller owns the surrounding syntax, including `endobj`.
The [unfiltered twin](../fixtures/synthetic/hello.pdf) starts the keyword at 372, stores the same 44 bytes at `[379,423)` and resumes at 433.

Under §§7.3.8.1–2 and Table 5 the opening EOL is LF or CRLF. Only the encoded length locates the end of the data.
A single optional CR, LF or CRLF may precede the exact closing keyword. The next byte must be PDF whitespace or a delimiter, or the input must end.
For example, `>>stream\r\n\x00\nendstream\n%X\r\nendstream\nendobj` at offset 2 with length 14 returns
`000a656e6473747265616d0a2558` from `[10,24)` and resumes at 35. The apparent first marker is data.

| Failure | Meaning |
| --- | --- |
| `InvalidStart`, `InvalidEol` | Invalid offset or opening keyword, or missing required line break |
| `Truncated`, `InvalidEnd` | Declared length exceeds the remaining input, or the marker at that extent is malformed |
| `UnsupportedFilter` | Caller supplied `.Unsupported` for a filter or parameter combination outside this subset |
| `OutputTooLarge` | The unfiltered copy or zlib output would exceed the caller's cap, including at finalization |
| `Flate(error)` | Blood's zlib error, including malformed data, invalid checksum or block limit |

Framing is checked first. Failure returns no bytes or next cursor. Use `.Unfiltered` for raw bytes or `.FlateDecode` for exactly one zlib member with default parameters (§7.4.4).
The caller must resolve the dictionary, exclude external streams and handle encryption before calling. No reference lookup, predictors or filter chains are implemented.
The output limit is per call. It bounds the decoded length and does not account for decoder workspace or other objects.

## Text instructions

Start with `visceral.instructions.State {}`. Pass each already delimited `Token` to
[`step(mut state, source, token)`](../src/instructions.blood) in source order. Keep the same decoded
source throughout. The caller owns the cursor and supplies the operand types. Only `Word` tokens
are read as raw bytes. A name, number, byte string or validated text array occupies one slot.
For example, in the [greeting](../tests/specification/content.json), the two numbers at
`[13,15)` and `[16,19)` produce no output until `Td` at `[20,22)`. That step returns both
number tokens in order along with the operator and its word token.

| Word | Operands in source order | Allowed context |
| --- | --- | --- |
| `BT` | None | Outside text |
| `ET` | None | Inside text |
| `Tf` | Name, Number | Either, selects a font until replaced |
| `Td` | Number, Number | Inside text |
| `Tj` | Bytes | Inside text with a selected font |
| `TJ` | TextArray | Inside text with a selected font |

Every emitted instruction empties the slots. Stop on error. A rejected step leaves both slots
and the text and font flags untouched. `InvalidSpan` rejects an empty or out-of-bounds range or
overlap with pending operands. The caller maintains ordering across instructions. `Unsupported`
covers every other spelling. `Operands` covers excess operands and signature errors. `TextScope`
and `MissingFont` report context errors. At EOF require `complete(state)` after all steps succeed.
It accepts empty input and rejects open text or leftover operands.

The assembler does no tokenization, string decoding, array validation, compatibility handling,
resource lookup, graphics-state restoration or rendering. [Fuzz cases](../tests/fuzz/instruction_tests.blood)
vary keyword offsets, lengths and bytes independently of the finite proof.

## TJ arrays

Call [`visceral.tj.read(input, start, mut elements, mut output, decode)`](../src/tj.blood) at the opening `[` in decoded content. Section 7.3.6 permits empty arrays and preserves order. Section 9.4.3 restricts each element of a `TJ` operand to a string or number. An adjustment retains the exact [numeric value](#numeric-objects) and its sign. The text instruction interpreter owns positioning and the following operator.

In the [mixed example](../tests/specification/content.json) `[(A) -120 <42>] TJ`, the result has `source = [0,15)`, `count = 3` and `written = 2`. Resume scanning at `source.end`. Each source span is absolute and excludes its end. Each `Bytes` range indexes the caller's decoded output.

| Source | Value | Output |
| --- | --- | --- |
| `[1,4)` | `Bytes([0,1))` | `41` |
| `[5,9)` | `Adjustment(Integer(-120))` | |
| `[10,14)` | `Bytes([1,2))` | `42` |

The [scanner](../src/boundaries.blood) skips outer comments and whitespace. The reader hands each `(` or `<` to a trusted string decoder with the full input, absolute opener and remaining output slice. That decoder validates exactly one string, writes its bytes at the start of the slice and returns the absolute exclusive end and relative byte count. The callback below dispatches to the literal and hexadecimal string readers. The [unit cases](../tests/specification/tj_tests.blood) and [fuzzer](../tests/fuzz/tj_tests.blood) supply prevalidated strings. The fixed [playground example](../playground/README.md#inspect-bytes) obtains its string bytes from pdf-lib.

On failure discard both scratch buffers. No validated array or next cursor is returned. A missing opener gives `ExpectedArray`. EOF before the closing bracket gives `Unfinished`. After checking for the close, each new token requires an element slot (`ElementsFull`) before validation. Invalid elements give `Malformed`, including nested arrays, dictionaries, names, booleans and bad numeric syntax. Numeric limits give `OutOfRange`. String errors propagate in decoder order, so a short buffer (`OutputTooSmall`) can precede an unfinished string. An impossible cursor, mismatched closer or excessive byte count gives `InvalidStringResult`. These checks cannot detect a decoder that returns the wrong bytes within plausible bounds.

With both string readers present, the following callback connects their `read` APIs. Pass `strings` as the last argument of `visceral.tj.read`.

```blood
namespace visceral.tj

pub fn strings(input: [u8], start: u64, mut output: [u8]) -> Result<Decoded, Error> {
    if start >= input.len() { return .Err(.Malformed) }
    if input[start] == '(' {
        return match try visceral.literals.read(input, start, mut output) {
            .Ok(s) => .Ok(.{ end: s.end, written: s.written }),
            .Err(.Unfinished) => .Err(.Unfinished),
            .Err(.OutputTooSmall) => .Err(.OutputTooSmall),
            .Err(.Malformed) => .Err(.Malformed),
        }
    }
    match try visceral.hex_strings.read(input, start, mut output) {
        .Ok(s) => .Ok(.{ end: s.end, written: s.written }),
        .Err(.Unfinished) => .Err(.Unfinished),
        .Err(.OutputTooSmall) => .Err(.OutputTooSmall),
        .Err(.Malformed) | .Err(.Dictionary) => .Err(.Malformed),
    }
}
```

## Classic cross-reference sections

[Blood reader](../src/xref.blood) · ISO 32000-1 §§7.5.4–7.5.6, §7.5.8.4 Table 19

1. Pass the original file bytes to `visceral.xref.read_latest(input, max_entries)`. It reads the last three lines backwards and requires the offset to name a section before `startxref`. There is no keyword search through payloads or fallback to an older revision. For an already known absolute offset, use `read_at(input, offset, max_entries)`. That call needs no footer.
2. Both return a pending section. Its `dictionary` is the absolute offset of the first `<` in `<<`. Give that position to a separate dictionary reader. `row_count` returns the provisional classic row count or `.None` for an indirect dictionary candidate. An indirect candidate requires a positive object number and a generation below 65535. The object and dictionary readers must confirm the stream and its `/Type /XRef` before reporting it as unsupported.
3. Call `finish(input, move section, parsed)` with the **same bytes** and the dictionary reader's result. A trailer supplies the exclusive end after `>>` and the presence of a decoded top-level `/XRefStm` key. For the latest section, only whitespace and comments may intervene before the final footer. A hybrid trailer produces `UnsupportedHybrid`, a confirmed indirect cross-reference stream produces `UnsupportedStream`, and a wrong target or inconsistent extent produces `Malformed`. The reader never guesses dictionary keys by searching raw bytes. The tests supply dictionary facts explicitly.

A successful result contains the rows in physical order. Each has an absolute source position, object number, generation and either an in-use byte offset or the next free object number. The latter can exceed the file length. Numbering restarts at each subsection and duplicate object numbers in one section fail. Object 0, when present, must be free with generation 65535. Retired generations cannot be reused.

**Local policies.** Use LF, CR or CRLF for line breaks. Require separate unpadded `startxref`, unsigned decimal offset and `%%EOF` lines with at most one final line break. The xref line and subsection headers permit trailing spaces. For indirect stream candidates, reject an earlier percent sign on the same line. Without parsing the preceding object, it could start a comment that hides the header (§7.2.3). This conservative rule can also reject a percent sign inside earlier data on that line. Separate the two unsigned header numbers with a single space. Rows are exactly 20 bytes with SP CR, SP LF or CR LF endings. Require positive counts except for the single `0 0` header in an empty hybrid section (§7.5.8.4 example 2). Offsets of live objects must be positive and precede the section. Linearized layouts with forward offsets and repair of damaged files are outside this reader.

Decimal values and exclusive object range ends must fit in `u64`. The caller chooses the total row budget per section. The reader checks remaining input by division before iterating and returns `Limit` on budget exhaustion. Storage grows with actual rows up to that limit, including a set for duplicate detection. Neither a large starting number nor a declared count reserves storage. Parsing is expected linear time in examined bytes.

**Resolution remains separate.** A section can be sparse or reordered. A file reader still has to validate the header, dictionary and `/Size`, follow `/Prev` with cycle and aggregate resource limits, enforce initial-section coverage, and prefer the newest row even when it marks an object free. Checking complete free chains, object headers, identity at a given address and payload boundaries requires other layers. No dictionary, stream or indirect object is decoded here.

**Examples.** In `hello.pdf`, the final suffix `startxref\n441\n%%EOF\n` identifies six rows and the dictionary starts at byte 578. In `hello-flate.pdf` the corresponding positions are 470 and 607. An [in-memory update](../tests/specification/xref_tests.blood) adds a literal with false footer lines, then a new catalog. The latest section at 730 lists objects 6 and 1 at 624 and 681. [pypdf 6.21.4](../tests/differential/reference.py) reports the same offsets after merging the older entries. It warns about the nonzero subsection start, which §7.5.6 permits for an update.

The suffix, fragments, benchmark and [generated inputs](../tests/fuzz/xref_tests.blood) are original synthetic exercises redistributable with Visceral. The generated cases vary padding bytes, address ranges, generations, free links, subsection count, order, lengths and line endings. A separate check replaces each byte of a free row by all 256 values. The [offline playground](../playground/README.md#inspect-bytes) displays the pending locations.

## Reference checks

The [reference suite](../tests/differential/reference.py) checks 17 streams. Sixteen agree with pypdf 6.21.4. One deliberately records a difference. In `unescaped-crlf`, the input contains X, an actual CRLF and Y inside parentheses. Section 7.3.4.2 requires `580a59`. pypdf produces `580d0a59`. Both byte sequences, the input, the clause and the library version are pinned. If either result changes, review the rule and update the test explicitly. The [model replay and Blood reader](../tests/specification/literal_tests.blood) check the ISO answer separately.

The `numeric-objects` stream is a hand-written synthetic drawing fragment using the numeric spellings from §7.3.3 examples 1 and 2. It contains no copied PDF pages or assets and may be redistributed with the tests. The JSON comparison distinguishes `4.0` from `4`. The [Blood cases](../tests/specification/number_tests.blood) separately check precision and range beyond this example, all 256 possible bytes before and after `7`, and the two example formats that §7.3.3 excludes. [Generated cases](../tests/fuzz/number_tests.blood) vary the sign, decimal point and zero padding, append a forbidden suffix and probe both signed limits with 19 and 20 digits.

The [ISO table check](../tests/specification/iso_tables.py) reads the published decimal and hexadecimal columns and delimiter glyphs. The reference job compares these columns to the reviewed table values. The Blood job compares the exact data used by both native and VM tests to the same values. Run both with `make iso-tables PYTHON=.venv/bin/python`. The standard stays outside Git and CI artifacts.

The [Flate check](../tests/fuzz/exhaustive.py) runs the bounded stream reader and compares 52 positions × 256 replacement values × 65 output budgets against Python zlib. This includes replacements equal to the original byte. For valid streams it checks all output bytes and the exact budget error. For damaged streams a decoder may reach the limit before finding the damage. Such an input must still be rejected. This finite check complements the randomized VM test.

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
