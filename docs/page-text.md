# Unicode from a selected page

Open a classic PDF once with the [file reader](file-reader.md). Give
[page_text.extract](../src/page_text.blood) that reader, a zero-based page index and
limits. It decodes the selected page once, in stream order, and reads its entire
[Extended instruction sequence](specification.md#content-pipeline).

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

Success gives Unicode scalars in showing order. The [records](specification.md#unicode-extraction)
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
across graphics saves and restores. Composite fonts are rejected because they
require a separate code segmentation policy.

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

## Local limits and checks

The reader's decoding limits apply first. Before allocating pipeline scratch the
text step checks the decoded source cap (1 MiB by default). The source also bounds
the number of instructions and input operands. Run limits allow 256 distinct
names, 262,144 decoded code bytes and 262,144 pieces. Unicode output defaults to
1,048,576 scalars. `limits.fonts` bounds unique fonts, object loads, individual
map streams and their combined decoded size. Each distinct fallback font reloads
its owner once by terminal identity and dictionary offset, with at most two more
bounded lookups for the descriptor and encoding. Each call starts fresh.

The [examples](../tests/specification/page_text_tests.blood) check that the
25-byte stream in `mapped.pdf` consumes through EOF and maps `<21>` at [15,19)
to `fi`. The [generated two-page file](../fixtures/synthetic/page_text.blood)
and mixed `page-text` fragment are original, redistributable test inputs. The
reference checks the fragment's operators and raw codes. Blood checks the
handwritten scalar sequence, two embedded misses and adjustment separately.
See [finite coverage](../tests/verification/README.md#page-text-refinement)
and [generated font switches](../tests/fuzz/page_text_tests.blood).
