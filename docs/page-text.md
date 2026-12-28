# Unicode from a selected page

Open a supported PDF once with the [file reader](file-reader.md). Give
[page_text.extract](../src/page_text.blood) that reader, a zero-based page index and
limits. It decodes the selected page once, in stream order, and reads its entire
[Extended instruction sequence](specification.md#content-pipeline). Paths and device colours
are validated without painting. For [marked content](specification.md#marked-content)
and Identity-H, use [`extract_tagged`](#tagged-page-text) with the same arguments.

```blood
let reader = visceral.reader.open(move file, .{})?
let page = visceral.page_text.extract(reader, index, .{})?
match page.extraction {
    .Ok(out) => {
        for record in out.text.records {
            let span = record.piece.source
            let spelling = page.decoded.bytes[span.start..span.end]
            let range = record.scalars
            let unicode = out.text.scalars[range.start..range.end]
            // Check record.outcome before using unicode.
        }
    },
    .Err(reason) => { /* The decoded page and stream ranges remain available. */ },
}
```

## What the result means

Reading or decoding a page can fail with a [reader error](file-reader.md#local-limits-and-errors).
Once decoding succeeds, `Page.decoded` retains the concatenated bytes and source
stream ranges even if `Page.extraction` fails. A text error discards all partial text.
Content errors preserve pipeline offsets. Font, metadata, encoding and composite
errors carry the zero-based instruction index. Run errors carry their instruction
index and extraction errors their piece index.

Ordinary extraction gives Unicode scalars in showing order. The [records](specification.md#unicode-extraction)
preserve the source string or adjustment span, object, run, outcome and scalar range.
A code span addresses `out.codes`. Several codes can share the same spelling.
Use `out.fonts[record.piece.font - 1]` for the resolved identity and mapping policy.
Font IDs are local to one selection. Missing maps, unmapped codes and codes outside
a map's codespace have distinct records and emit no scalars. Empty strings and
numeric adjustments also have records. No layout, spaces or line breaks are inferred.

## Selecting a mapping

Under ISO 32000-1:2008 §§7.8.3, 9.3–4 and 9.6, each distinct decoded `Tf` name
resolves in the selected page's resources, including inheritance. Only referenced
fonts are loaded. Names are sorted for run assembly. Aliases share a font ID.
Repeated names reuse the same binding. The assembler restores the selected font
across graphics saves and restores. A named graphics state (`gs`) may change the
font. Showing text then requires another `Tf` or a restore of a known selection.
The ordinary `extract` entry point rejects composite fonts and marked boundaries.

1. A simple font's embedded ToUnicode map takes precedence under §§9.10.2–3.
   This includes codes with no mapping. Invalid declared maps fail the selection's
   text step. The implementation never retries a miss with an encoding.
2. Without a map or an encoding, a code yields `MissingMap`. With an explicit
   encoding, the only supported fallback is WinAnsi for a nonsymbolic Type 1 or
   TrueType font. Both a name and a dictionary with an explicit `BaseEncoding`
   are accepted. A dictionary's optional `Type` must be the name `Encoding`
   (§9.6.6, Table 114). A `Differences` array, even empty, disables this fallback.
3. A descriptor must have type `FontDescriptor`, a matching `FontName` and integer
   `Flags` with Nonsymbolic set and Symbolic clear (§9.8.2). Without a descriptor
   only exact Latin standard Type 1 names qualify (§9.6.2.2). Symbol and
   ZapfDingbats never qualify. A standard name alone provides no encoding.
   The encoding and descriptor themselves may be indirect. This bounded subset
   requires direct metadata fields inside those dictionaries and direct font
   subtype and base names for fallback. Unsupported metadata fails explicitly.

A direct null or a reference resolving to a null object counts as an absent
`Encoding` or `FontDescriptor` (§7.3.9). Missing encoding skips descriptor
inspection. A missing descriptor still requires a Latin standard Type 1 font.
Stale references, unresolved targets and cycles remain errors.

## Tagged page text

[`visceral.page_text.extract_tagged(reader, index, limits)`](../src/tagged_page_text.blood)
consumes [marked events](specification.md#marked-content) through EOF and sends every
ordinary instruction to the same [run assembler](text-runs.md). A mark cannot interrupt
a path or cross a text object boundary. All font, string and graphics checks still
apply inside replacement text.

For a Type 0 font this call requires an embedded ToUnicode map and an explicit
`/Encoding /Identity-H` on the resolved dictionary. The name may be indirect.
Each decoded showing string must contain complete two-byte codes (§9.7.5.2).
Pairs cannot cross strings in a `TJ` array. Unicode comes from ToUnicode, including
its usual unmapped and out-of-codespace outcomes. Other composite encodings fail.

Membership follows §14.6.3 independently at each nesting level. A sequence
containing a clipping object and no visible object includes its clips and
forbids `q` and `Q` inside it. With visible content, ordinary `7 Tr` text and paths ending
in `W n` or `W* n` fall outside the sequence. Excluded text still maps normally.
Invisible `3 Tr` text and paths ending in plain `n` always belong. Modes 4–6
paint as well as clip and count as visible, as do painted paths. The rendering
mode and selected font persist across text objects. Each `q` saves both for `Q`.

A text show with no decoded character bytes neither paints nor clips (§9.3.6).
It keeps its run ID. An empty string or adjustment keeps its own source record.
An empty array has no records. In the original, redistributable
[`empty-text-show` example](../tests/specification/content.json), the mode 7
array `[() -3 <>]` between two visible strings contributes three records.
At the end of the 98-byte stream the replacement `X` covers all seven records.
Adding a character to the final string would split the replacement and cause `Disjoint`.

Only `3 Tr` affects Type 3 glyphs (§9.3.6). The reader uses the resolved
subtype at each show and counts Type 3 text in other modes as painted for
membership. It does not render or inspect glyph programs. The original mode
still applies when switching fonts. A text object that has entered modes 4–7
must stay in those modes until `ET`. Marked-content failures still take
precedence over a pending font error.

In the original, redistributable [Type 3 example](../fixtures/synthetic/type3_marked.blood),
the 76-byte fragment shows `AB` at [35,39) in mode 7 and `CD` at [62,66)
in mode 0 with an ordinary font. The resulting text is `BADC`. Replacing
the tag with inline `ActualText` of `X` covers records [0,4). If both
fonts use mode 7, only the second show clips, giving `BACD` or `XCD`.

The original redistributable [marked-clipping example](../tests/specification/marked_clip_tests.blood)
ends at byte 68. It keeps `AB` at [35,39) in authored order and reverses `CD`
at [54,58), giving `ABDC`. With an inline `ActualText` value of `X` in place of
the reverse tag, only the last two records are covered and the result is `ABX`.
One replacement has one record interval. If an excluded show would split that
interval, the selection fails with `Disjoint` and returns no partial text.

The decoded tag `/ReversedChars` on `BMC` or inline `BDC` reverses character
codes **within each show string** (§14.8.2.3.3). This includes `Tj`, both quote
operators and each string of `TJ`. Strings, adjustments and operators stay in
stream order. Nested occurrences apply once. A one-code string stays unchanged,
even when a writer positions every glyph separately in visual order. The reader
does not infer bidirectional layout or check the writer's restriction on interior
spaces.

After successful extraction, records follow the resulting code order, including
misses. Each record still addresses its original string and its original bytes
in `out.codes`, so code offsets can decrease. Scalar ranges follow the output.
An expansion such as `fi` stays intact. The pass skips covered records and
leaves replacement strings untouched. It visits records in order and reorders each
eligible string in place. The source cap bounds show and scope counts. The
marked depth cap bounds the active stack.

The original, redistributable [example](../fixtures/synthetic/reversed.blood)
ends at byte 97. The codes `0021`, `0022` and `0023` map to `A`, `fi` and `B`.
The string at [30,40) gives `fiA`. The array gives `ABBfi`, then an unmarked
string gives `Afi`. The [reference](../tests/differential/reference.py) applies
the clause to pypdf's raw operands. [Parser tests](../tests/specification/reversed_tests.blood)
and [generated arrays](../tests/fuzz/reversed_tests.blood) check provenance,
limits and order.

A `/Span` with inline `/ActualText` emits its text once (§14.9.4). This includes
graphic-only scopes. An empty value suppresses the covered text. Adjacent
replacements concatenate directly. The [text string decoder](../src/actual_text.blood)
uses UTF-16BE after an initial `FE FF`, including surrogate pairs, and PDFDocEncoding
otherwise (§7.9.2.2, Table D.2). Undefined bytes, malformed UTF-16, Unicode language
escapes, named property lists, other tags with `ActualText` and nested replacements
fail explicitly. Ordinary marks can nest. The call does not traverse structure trees.

Use `out.text.scalars` for the complete result. Each `out.replacements` entry links
three half-open ranges in content order.

| Field | Range |
| --- | --- |
| `source` | Original value including delimiters in `page.decoded.bytes` |
| `records` | Covered entries in `out.text.records`, possibly empty |
| `scalars` | Replacement in `out.text.scalars`, possibly empty |

Covered codes retain their original font, code bytes, source, object and run.
Their outcome is `Covered`, with an empty scalar range at the end of the
replacement. Adjustments and empty strings retain their outcomes. The scalar
limit counts only emitted text. Marked and replacement errors carry decoded byte
offsets. Instruction indices count ordinary events. Extraction errors keep their
original piece indices.

The [original example](../fixtures/synthetic/tagged_page_text.blood) is
redistributable. At EOF (byte 95), `00 21 00 22 00 21 00 21` yields `AfiA`.
The string at [39,53) supplies `fe ff 00 66 00 69` and covers records [1,3).
The [reference](../tests/differential/reference.py) checks the raw fragment against
pypdf. [Parser tests](../tests/specification/tagged_page_text_tests.blood)
and [generated scopes](../tests/fuzz/tagged_page_text_tests.blood) check output,
provenance and rejection.

## Local limits and checks

The reader's decoding limits apply first. Before allocating pipeline scratch the
text step checks the decoded source cap (1 MiB by default). The source also bounds
the number of instructions and input operands. Run limits allow 256 distinct
names, 262,144 decoded code bytes and 262,144 pieces. Unicode output defaults to
1,048,576 scalars. `limits.fonts` bounds unique fonts, object loads, individual
map streams and their combined decoded size. The first selected name loads the
resource path. Subsequent names in the same call share the parsed owner of the
`/Font` dictionary. Each new font uses its validated dictionary for WinAnsi or
Identity-H checks. Indirect fonts, encodings and descriptors still have their
own bounded lookups. Tagged extraction defaults to
64 nested marks, 256 nodes per inline dictionary and 4,096 replacements.
Each call starts fresh.

The [examples](../tests/specification/page_text_tests.blood) check that the
25-byte stream in `mapped.pdf` consumes through EOF and maps `<21>` at [15,19)
to `fi`. The [generated two-page file](../fixtures/synthetic/page_text.blood)
and mixed `page-text` fragment are original, redistributable test inputs. The
reference checks the fragment's operators and raw codes. Blood checks the
handwritten scalar sequence, two embedded misses and adjustment separately.
See [finite coverage](../tests/verification/README.md#page-text-refinement)
and [generated font switches](../tests/fuzz/page_text_tests.blood).
