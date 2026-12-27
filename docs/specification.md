# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2, 7.3.3–5, [plain tokens](#plain-tokens) | [Greeting, adjacent delimiters, binary separators and rejected inputs](../tests/specification/plain_tests.blood) | Plain token grammar | [Transition and EOF checks](../tests/verification/plain_refinement_tests.blood) |
| 7.2.2–3 Token boundaries and comments | [Separators, adjacency, binary data, literal handoff, truncation](../tests/specification/boundary_tests.blood) | Lexical boundaries | [Proved for the scanner step](../tests/verification/README.md#scanner-refinement). [Replays and fuzzing](../tests/fuzz/boundary_tests.blood) check ranges. |
| 7.3.3 Numbers | Signed integers, decimals | Only an operand category | Pending |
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

## Reference checks

The [reference suite](../tests/differential/reference.py) checks 16 streams. Fifteen agree with pypdf 6.21.4. One deliberately records a difference. In `unescaped-crlf`, the input contains X, an actual CRLF and Y inside parentheses. Section 7.3.4.2 requires `580a59`. pypdf produces `580d0a59`. Both byte sequences, the input, the clause and the library version are pinned. If either result changes, review the rule and update the test explicitly. The [concrete model replay](../tests/specification/literal_tests.blood) checks the ISO answer separately.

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
