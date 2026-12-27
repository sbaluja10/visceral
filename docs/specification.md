# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2–3 Token boundaries and comments | All six whitespace bytes in one stream, adjacent delimiters, CR after comment | Lexical boundaries | Pending |
| 7.3.3 Numbers | Signed integers, decimals | Only an operand category | Pending |
| 7.3.4.2 Literal strings | Nested, escaped, continued, octal, operator as data | Literal strings | Pending |
| 7.3.4.3 Hex strings | Odd trailing nibble | Outside current models | Pending |
| 7.3.5 Names | Escaped character in a font name | Only an operand category | Pending |
| 7.3.6 Arrays | Mixed `TJ` elements | Prevalidated array only | Pending |
| 7.3.8 Streams | Known length and paired one-page files | Encoded extent and decoded budget | Pending |
| 7.4.4 FlateDecode | Independent zlib bytes, exact limit, checksum failure, mutated streams | Abstract output bursts only | Pending |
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

Context determines what the byte means. For example, `%` starts a comment in outer syntax and is data inside `(50%)`. The predicates classify the byte alone. A future tokenizer must keep track of that context.

## Adding a concrete case

Edit [content.json](../tests/specification/content.json). Give each case a unique ID, a clause number, a stream fragment and the expected instruction sequence. Fragments can isolate one operator without the surrounding page state. The formal operator model separately checks where instructions are legal.

Each instruction is an operator followed by an array of operands. Names retain their leading slash. Strings use lowercase hexadecimal byte values because a font may map the same byte to different characters. The input field uses Latin-1 as a one-to-one mapping from JSON code points to bytes. No font decoding occurs here.

```json
{
  "id": "operator-in-string",
  "clause": "7.3.4.2",
  "stream": "(ET) Tj",
  "expect": [["Tj", [{"bytes": "4554"}]]]
}
```

The [reference runner](../tests/differential/reference.py) checks those expectations against pypdf. A disagreement calls for reviewing the clause and the input. Keep the expected answer independent of the reference implementation.

For file-level examples, put a synthetic one-page PDF in [fixtures/synthetic](../fixtures/synthetic/) and name it in the case's `pdfs` list. The suite checks every file against the expected decoded stream. The [Blood tests](../tests/specification/stream_tests.blood) also pin the known 44-byte payload and its independently compressed form.
