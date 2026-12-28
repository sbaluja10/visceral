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
Once decoding succeeds, `Page.decoded` retains the page bytes and any successfully
decoded forms even if `Page.extraction` fails. A text error discards all partial text.
Content errors preserve byte offsets. Font, metadata, encoding, XObject and run
errors carry a zero-based instruction index in execution order, counting each
`Do` and entering the invoked form immediately. Extraction errors index pieces.

Success gives Unicode scalars in showing order. The [records](specification.md#unicode-extraction)
preserve the source string or adjustment span, object, run, outcome and scalar range.
A code span addresses `out.codes`. Several codes can share the same spelling.
Use `out.fonts[record.piece.font - 1]` for the resolved identity and mapping policy.
Font IDs are local to one selection. Missing maps, unmapped codes and codes outside
a map's codespace have distinct records and emit no scalars. Empty strings and
numeric adjustments also have records. No layout, spaces or line breaks are inferred.

## Executing Do

ISO 32000-1:2008 §8.2 Figure 9 and §8.8 Table 87 allow `Do` with one name
outside a text object. The Extended pipeline validates this signature. The
standalone run assembler rejects `Do` because it has no resource provider.
The page reader resolves the decoded name against the active `/XObject`
dictionary and checks the terminal stream identity and framing.

- An image contributes no characters. The reader checks the subtype and
  positive dimensions. Pixel filters, colour spaces, samples and OCR are
  outside text extraction. Use the [metadata reader](xobjects.md) for its
  additional checks on pixel declarations.
- A form executes at the call site (§8.10). Its `/Resources` replaces the
  caller's dictionary in full. With that entry absent the legacy rule in
  §7.8.3 selects the page resources, including for nested forms. Graphics
  state starts with the caller's selected font and clipping mode. The form
  has independent operand, text and save scopes. At a clean EOF the caller
  resumes unchanged. Matrices and bounding boxes are validated without
  computing layout, clipping or visibility.
- The first `page.contents` entries of `page.decoded.sources` describe the
  concatenated page streams. Every decoded form occurrence appends one source
  with a terminal object ID and encoded file range. Its decoded bytes have
  their own EOF. Records point into that same byte buffer. Offsets can
  decrease when execution returns from a form.
- A terminal stream ID already on the active path is a cycle. Separate
  invocations of a completed form execute again. Unknown subtypes, missing
  bindings, external streams, reference forms, unsupported filters on forms
  and unsupported nested instructions all fail explicitly.

The original redistributable [example](../fixtures/synthetic/invocations.blood)
reads `BT/F 9 Tf(A)Tj ET /I Do /#58 Do /X Do BT(D)Tj ET` through byte 48.
Image I contributes no text. Form X shows B and invokes a Flate-compressed
form showing C. The resulting code bytes are `41 42 43 42 43 44`. Each
three-byte source string starts at 9, 58, 74, 92, 108 or 40 in show order.
The [reference check](../tests/differential/reference.py) uses pypdf to read
the operations and compressed bytes independently of Blood.

## Selecting a mapping

Under ISO 32000-1:2008 §§7.8.3, 9.3–4 and 9.6, each distinct decoded `Tf` name
resolves in the current resource scope. Only referenced fonts are loaded.
Aliases share a font ID. Repeated names in the same scope reuse their binding.
The assembler restores the selected font
across graphics saves and restores. Composite fonts are rejected because they
require a separate code segmentation policy.

1. A simple font's embedded ToUnicode map takes precedence under §§9.10.2–3.
   This includes codes with no mapping. Invalid declared maps fail the selection's
   text step. The implementation never retries a miss with an encoding.
2. Without a map or an encoding, a code yields `MissingMap`. With an explicit
   encoding, the only supported fallback is WinAnsi for a nonsymbolic Type 1 or
   TrueType font. Both a name and a dictionary with an explicit `BaseEncoding`
   are accepted. A `Differences` array, even empty, disables this fallback.
3. A descriptor must have type `FontDescriptor`, a matching `FontName` and integer
   `Flags` with Nonsymbolic set and Symbolic clear (§9.8.2). Without a descriptor
   only exact Latin standard Type 1 names qualify (§9.6.2.2). Symbol and
   ZapfDingbats never qualify. A standard name alone provides no encoding.
   The encoding and descriptor themselves may be indirect. This bounded subset
   requires direct metadata fields inside those dictionaries and direct font
   subtype and base names for fallback. Unsupported metadata fails explicitly.

## Local limits and checks

The reader charges each page stream and form occurrence against the same stream,
encoded and decoded allowances. The text step caps all decoded source bytes at
1 MiB by default and applies the remaining capacity before expanding each form.
A selection allows 4,096 attempted invocations and 32 active forms, with
[lookup limits](xobjects.md#result-and-limits) per call. An explicit stack
holds suspended callers. Run limits allow 256 distinct scoped names,
262,144 decoded code bytes and 262,144 pieces. Unicode output defaults to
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
