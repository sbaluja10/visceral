# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2, 7.3.3–5, [plain tokens](#plain-tokens) | [Greeting, adjacent delimiters, binary separators and rejected inputs](../tests/specification/plain_tests.blood) | Plain token grammar | [Transition and EOF checks](../tests/verification/plain_refinement_tests.blood) |
| 7.2.2–3 Token boundaries and comments | [Separators, adjacency, binary data, literal handoff, truncation](../tests/specification/boundary_tests.blood) | Lexical boundaries | [Proved for the scanner step](../tests/verification/README.md#scanner-refinement). [Replays and fuzzing](../tests/fuzz/boundary_tests.blood) check ranges. |
| 7.3.3 Numbers | [All eleven ISO spellings, limits and failures](../tests/specification/number_tests.blood) | [Complete tokens up to five bytes over six symbols](../tests/verification/number_tests.blood) | [9,331 calls](../tests/verification/number_refinement_tests.blood) |
| 7.3.4.2 Literal strings | Nested, escaped, continued, octal, [unescaped CRLF](../tests/specification/literal_tests.blood), operator as data | Literal strings | Pending |
| 7.3.4.3 Hex strings | Odd trailing nibble | Outside current models | Pending |
| 7.3.5 Names | Escaped character in a font name | Only an operand category | Pending |
| 7.3.6 Arrays | Mixed `TJ` elements | Prevalidated array only | Pending |
| 7.3.8 Streams | Pinned lengths, filters and encoded bytes in two one-page files | Encoded extent and decoded budget | Pending |
| 7.4.4 FlateDecode | Exact limit, checksum failure, [all one-byte replacements and limits 0–64](../tests/fuzz/exhaustive.py) on one stream | Abstract output bursts only | Pending |
| 7.8.2, 9.3–4 [Text instructions](#text-instructions) | [Greeting, mixed array, rejection and EOF](../tests/specification/instruction_tests.blood) | Six operator spellings, ordering, text scope | [Typed steps and EOF](../tests/verification/README.md#instruction-refinement) |
| 9.7.6.2, 9.10.2–3 [ToUnicode CMaps](#tounicode-cmaps) | [Decoded streams and code lookups](../tests/specification/tounicode_tests.blood) | [Two widths, eight forms](../tests/verification/tounicode_tests.blood) | [576 complete calls](../tests/verification/README.md#tounicode-refinement) |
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

## ToUnicode CMaps

Pass one complete decoded ToUnicode stream to [`visceral.tounicode.read`](../src/tounicode.blood).
Success consumes the entire input (`map.end`, including trailing trivia). Errors return no map.
Call `visceral.tounicode.lookup(map, code)` with the original bytes of **one** character code.
ISO 32000-1 §9.10.2 puts the font's ToUnicode mapping first. The caller supplies the code boundaries
and checks font consistency (one byte for a simple font). Font selection, stream dictionaries including
`/UseCMap`, filters, page traversal, fallback encodings and text layout are outside this API.
Callers must reject or resolve inherited maps before using this standalone reader.

| Result | Meaning |
| --- | --- |
| `Mapped { scalars, start, end }` | Owned Unicode scalar sequence in order. Half-open byte span of the mapping from the first source bracket through the destination, or the selected string alone for an array. |
| `Unmapped` | Legal code with no mapping. The caller decides how to handle the gap. |
| `OutsideCodespace` | Wrong width or a byte outside the declared bounds. |

The [synthetic example](../tests/specification/content.json) named `tounicode` is an original,
redistributable 195-byte ASCII stream. Bytes [121, 141) contain `<0021> <0023> <03B1>`.
The input bytes `00 22` select the second value, U+03B2 (β). A single `22` is outside the codespace.
`00 07` maps to U+1F680, `00 41` maps to U+0065 U+0301 and `00 42` is unmapped.
The [pypdf check](../tests/differential/reference.py) independently reads all six mappings.
It checks this two-byte case only. The [Blood tests](../tests/specification/tounicode_tests.blood)
cover mixed widths, malformed input, exact limits and truncation. The [generated property](../tests/fuzz/tounicode_tests.blood)
compares independently encoded Unicode values with equivalent `bfchar`, sequential and array declarations
across different widths, block splits and separators, then damages one byte in each spelling.

### Supported syntax and limits

- The [grammar](../src/cmap_syntax.blood) accepts `begincmap` through `endcmap`, optionally inside the
  §9.10.3 example's paired CIDInit resource wrapper. It recognises inert declarations for CMapName,
  CMapType 2, WMode and CIDSystemInfo (inline or `dict dup begin` with Registry, Ordering and Supplement).
  It neither validates font metadata nor runs PostScript. Unknown definitions, procedures, CID mappings,
  inherited maps such as `/Base usecmap` and external resources are unsupported. The reader never loads them.
- Use one or more codespace blocks before the mappings. Section 9.7.6.2 compares each byte separately.
  Codes are one to four bytes. Ranges must have equal widths, ordered bounds and no common code or
  ambiguous prefix. A leading sentinel preserves width internally. Source ranges in `bfrange` must share
  all bytes except the last and be completely covered, even across adjacent codespaces.
- Use hex strings with PDF whitespace, zero-padding a final high nibble. Comments may separate tokens.
  This subset accepts unsigned decimal counts 1–100, exact block terminators and exactly one array item
  per code. Literal-string mappings and other PostScript spellings are outside this subset.
- Section 9.10.3 permits up to 512 destination bytes. Require a nonempty sequence of complete UTF-16BE
  scalars. Preserve NUL, U+FEFF, supplementary characters and combining sequences without normalization.
  For a sequential destination, only its final byte increases. Reject the entire map if that byte would
  exceed 255. This keeps surrogate pairing unchanged. A sequential interval stores one destination.
- Local resource policy caps input at 4 MiB, codespaces at 256, dictionary size operands at 100 and
  stored entries at 65,536 (one per singleton, sequential interval or explicit array element).
  Every stored scalar consumes at least four hex digits apart from a possible padded last digit per
  destination. Storage grows with actual input and entries. Parsing compares codespaces pairwise,
  checks each mapping against at most 256 spaces, then sorts the entries. Hits use binary search plus
  copying at most 256 scalars. Misses also check codespaces.
- Local strictness rejects duplicate or intersecting mappings, including identical definitions in
  separate blocks. Errors distinguish `Unsupported`, `Malformed` (syntax, count or cardinality),
  `Missing` (no codespace before a mapping or no mappings at completion), `Range`, `Overlap`,
  `Utf16`, `Overflow` and `Limit`. The reader stops on the first detected error.

## Reference checks

The [reference suite](../tests/differential/reference.py) checks 18 streams. Seventeen agree with pypdf 6.21.4. One deliberately records a difference. In `unescaped-crlf`, the input contains X, an actual CRLF and Y inside parentheses. Section 7.3.4.2 requires `580a59`. pypdf produces `580d0a59`. Both byte sequences, the input, the clause and the library version are pinned. If either result changes, review the rule and update the test explicitly. The [concrete model replay](../tests/specification/literal_tests.blood) checks the ISO answer separately.

The `numeric-objects` stream is a hand-written synthetic drawing fragment using the numeric spellings from §7.3.3 examples 1 and 2. It contains no copied PDF pages or assets and may be redistributed with the tests. The JSON comparison distinguishes `4.0` from `4`. The [Blood cases](../tests/specification/number_tests.blood) separately check precision and range beyond this example, all 256 possible bytes before and after `7`, and the two example formats that §7.3.3 excludes. [Generated cases](../tests/fuzz/number_tests.blood) vary the sign, decimal point and zero padding, append a forbidden suffix and probe both signed limits with 19 and 20 digits.

The [ISO table check](../tests/specification/iso_tables.py) reads the published decimal and hexadecimal columns and delimiter glyphs. The reference job compares these columns to the reviewed table values. The Blood job compares the exact data used by both native and VM tests to the same values. Run both with `make iso-tables PYTHON=.venv/bin/python`. The standard stays outside Git and CI artifacts.

The [Flate check](../tests/fuzz/exhaustive.py) compares 52 positions × 256 replacement values × 65 output budgets against Python zlib. This includes replacements equal to the original byte. For valid streams it checks all output bytes and the exact budget error. For damaged streams a decoder may reach the limit before finding the damage. Such an input must still be rejected. This finite check complements the randomized VM test.

## Adding a concrete case

For each new fixture, document its origin and redistribution rights. For a parser change, follow the [feature development workflow](feature-development.md).

Edit [content.json](../tests/specification/content.json). Give each case a unique ID, a clause number, a stream fragment and the expected instruction sequence. Register its ID, clause and raw input in `REQUIRED_CASES` in the reference runner so deleting or replacing an example fails CI. Fragments can isolate one operator without the surrounding page state. The formal operator model separately checks where instructions are legal.

For ToUnicode streams use a map from source hex strings to Unicode sequences in place of page instructions.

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
