# From PDF bytes to a decoded page

[Blood API](../src/reader.blood) · ISO 32000-1:2008 §§7.3.7–10, 7.4.1, 7.5.2–6, 7.5.8, 7.7.2–3, 7.8.2

Give `open` an owned `Vec<u8>` and keep the resulting reader for the lifetime of the file.
For a borrowed slice, pass `input.to_vec()`. The reader performs no I/O.

```blood
let reader = visceral.reader.open(move file, .{})?
let pages = reader.pages()
for i in 0u64..pages.len() {
    let page = reader.contents(i, .{})?
    for source in page.sources {
        let encoded = reader.bytes()[source.encoded.start..source.encoded.end]
        let decoded = page.bytes[source.start..source.end]
        // Both slices describe one occurrence of source.id.
    }
}
```

## Opening and selecting

Opening builds one [current index](document.md) from classic tables or
[PDF 1.5–1.7 cross-reference streams](document.md#cross-reference-streams), then walks the catalog with the
[indexed object loader](indexed-objects.md). The read-only views `bytes()`, `document()`
and `pages()` refer to the same revision. Pages follow `Kids` order and retain all
[page descriptors](page-tree.md#descriptors-and-failures), including attribute owners,
exact coordinates, rotation, indirect identities and `Contents`. A bad page tree or
stream frame anywhere in the walk fails opening. The loader rejects encrypted files,
mixed histories and, by default, hybrid files. Set `document.allow_hybrid` for
[empty updates with a complete overlay](document.md#hybrid-indexes). It resolves [type 2 rows](indexed-objects.md#compressed-members)
on demand, including catalog, page tree, resource and page dictionaries.
With linearization enabled the hybrid option also accepts a checked packed suffix.
The [document text profile](specification.md#whole-document-text-compatibility)
enables [saved-index compatibility](document.md#saved-indexes-and-reserved-numbers),
including uniform LF-prefixed addresses and indexed updates immediately after a historical footer. The reader never fetches external files.

`contents(index, limits)` uses a zero-based page index. It reloads each selected
stream dictionary against the same index, checks for external data and applies the
[filter chain](specification.md#filter-chains). It concatenates the results in array
order without inserting or trimming bytes. Absent contents return two empty vectors.
A single stream contributes one source. Empty streams and repeated array members
each contribute a source, even when two decoded ranges start at the same offset.
A failure discards all partial output. Subsequent calls have fresh budgets.

Each source contains the terminal stream reference, the original encoded file span
and its exclusive `next` after `endstream`, and the half-open decoded page span
`[start, end)`. There is no shared cursor. A compressed stream has no implied
one-to-one mapping between a decoded byte and a file byte. For example, in
`hello-flate.pdf`, page 0 is object 3 and its stream is 5 0 R. File bytes
`[400,452)` decode to `BT\n/F1 18 Tf\n72 720 Td\n(Hello, Blood!) Tj\nET`
at `[0,44)`, with `next = 462`. The uncompressed fixture uses `[379,423)`.

## Indirect content filters

The document text profile sets `DecodeLimits.indirect_filter`. For a page or
Form stream with an indirect `/Filter` and no non-null `/DecodeParms`, the reader
follows the reference against the current index. The resolved name or array
uses the same filter planner, tail policy and page budgets as a direct declaration.
A top-level parameter reference may end at null or an absent, free or stale
target. This applies to both direct and indirect filters. The parameters and
filter share the object hop limit for each stream occurrence. Cycles, missing
filter targets, invalid filter types and nested filter references fail.
Non-null indirect parameters remain unsupported, as do separate non-null
parameters with an indirect filter. The default
is off. See the [worked case](../tests/specification/indirect_filter_tests.blood).

## Counted Flate line endings

ISO 32000-1 §§7.3.8.1–2 and Table 5 exclude the optional separator before
`endstream` from `/Length`. Section 7.4.4 requires a complete zlib stream.
The default rejects excess encoded bytes. For a file that counts the separator,
set `visceral.reader.DecodeLimits.flate_eol` for one selection.

| `visceral.filters.FlateEol` | Allowed bytes after the zlib member inside `/Length` |
| --- | --- |
| `.Strict` (default) | None |
| `.CountedLfOrCrLf` | None, LF or CRLF |
| `.CountedEol` | None, LF, CRLF or CR |

```blood
let page = reader.contents(0, .{ flate_eol: .CountedLfOrCrLf })?
let tagged = visceral.page_text.extract_tagged(reader, 0, .{
    decode: .{ flate_eol: .CountedEol },
})?
```

This compatibility option applies to page contents, invoked Forms and ToUnicode maps with
`/Filter /FlateDecode` or `/Filter [/FlateDecode]`, including PNG predictors.
The inflater verifies Adler-32 before reporting the consumed length. A counted
separator normally must touch `endstream`. An exact member can still have an
uncounted separator. Padding, junk, split CRLF and concatenated members fail.

A separate producer workaround allows exactly one unused LF inside `/Length`
followed immediately by LF or CRLF outside it and then `endstream`. This is
a local exception to §§7.3.8.1–2 and 7.4.4.1, disabled by default. It requires
both settings below. With either other mode the flag has no effect.

```blood
let page = reader.contents(0, .{
    flate_eol: .CountedEol, allow_flate_lf_before_eol: true,
})?
```

The reader checks the existing frame and the exact suffix after the verified
Adler-32. It never scans for the marker or shortens the member. For example,
the synthetic greeting with two dictionary spaces removed has the member at
`[398,450)`, LF at 450 and CRLF at `[451,453)`. The reader charges all 53
encoded bytes, reports `next = 462` and returns the original 44 bytes.
Without the flag, even `.CountedEol` returns `Flate(Malformed)`. The
[reference check](../tests/differential/reference.py) confirms the same
encoded extent and decoded bytes with pypdf and the one unused LF with zlib.
The exception excludes font programs, metadata and structural streams.

For [Type 1 FontFile](page-text.md#embedded-type-1-programs), either non-strict
mode allows LF or CRLF only. Raw stream and filter APIs, chains of multiple
filters, cross-reference streams, object streams and Type1C keep strict framing.

In the [counted greeting](../tests/specification/flate_eol_tests.blood) only
`/Length 52` changes to `/Length 53`. The extra byte is LF at 452.
Strict decoding gives `Decode(5 0 R, Flate(Malformed))`. Both opt-ins charge
and report all 53 bytes at `[400,453)`, keep `next = 462` and return the same
44 bytes, with the text operand at `[23,38)`. The independent
[reference check](../tests/differential/reference.py) confirms that pypdf
decodes the greeting and Python zlib leaves exactly one LF unused.

## Compact object zero

By default, `open` returns `Document(Malformed)` for the nonstandard
[compact free head](xref-streams.md#compact-object-zero) found in some TeX and PyMuPDF files.
To accept it for one file, set the option on the document limits.

```blood
let reader = visceral.reader.open(move file, .{
    document: .{ allow_compact_object_zero: true },
})?
```

Complete initial streams with a two- or three-byte offset and a one-byte generation
may also use generation zero under the [document compatibility constraints](specification.md#whole-document-text-compatibility).
With four-byte offsets and a one-byte generation, a dense initial stream
can use generation zero only with a nonzero link to a validated free row.
A later revision cannot change that list. Other ordinary compact streams
require a free object 0 with generation 255. Its link may
be zero or start a [validated free list](document.md#cross-reference-streams).
For dense initial streams, `/W [1 2 2]` and `/W [1 3 2]` also admit an all-zero
free head if every other row is live. The one-byte generation layouts are `/W [1 2 1]`, `/W [1 3 1]` and `/W [1 4 1]`.
The index keeps the encoded generation and marks the object free. Classic tables,
other entries, revision checks and budgets use the same rules in both modes.
Omit the option on the next open to return to strict handling.

For [linearized bases](document.md#linearized-classic-tables),
set `document.allow_linearized`. The separate `document.allow_linearized_row_start`
accepts a classic `/T` pointing exactly to the first row. When using
[paired streams](document.md#linearized-streams), enabling compact heads
also allows an all-zero empty free head in the low range. An unsaved
page tree must agree with the declared count and first page. After a
[validated update](document.md#saved-indexes-and-reserved-numbers),
the latest root and page tree take precedence.

The linked variant in the [reader test](../tests/specification/compact_reader_tests.blood)
and [reference](../tests/differential/reference.py) changes the compact greeting
to `/Size 10` and `/Length 60`. It replaces row 0 with `00 00000009 ff` and
appends rows 8 and 9, `00 00000000 01 00 00000008 00`. The dictionary ends
at 497 and the ten rows occupy [505,565). pypdf 6.21.4 returns the same
stream bytes and extracts `Hello, Blood!` from page 3 0 R. Blood checks
the 0 → 9 → 8 → 0 links, retains the three generations, and reports the
same text from content bytes [144,188). Strict Blood returns `Document(Malformed)`.

[hello-compact.pdf](../fixtures/synthetic/hello-compact.pdf) reuses the first
437 bytes of the [packed greeting](../fixtures/synthetic/hello-packed.pdf).
Its new synthetic suffix and the in-memory variants are original examples
redistributable with Visceral. Object 7 has a dictionary ending at 496 and
eight rows at [504, 552). Object zero occupies [504, 510). The
[reader test](../tests/specification/compact_reader_tests.blood) and
[pypdf reference](../tests/differential/reference.py) select page 3 via
object stream 6. Stream 5 supplies the 44 greeting bytes at [144, 188).
The decoded span is [0, 44) and `next` is 198.

For an independent check, create 1, 2 and 12 pages with PyMuPDF 1.26.7,
insert `Page N probe` at (72, 100) on each page and save with
`use_objstms=1`, once each with `deflate=0` and `deflate=1`. The native
reader and offline inspector rejected all six original files in strict mode.
With the option enabled, all 30 pages matched pypdf 6.21.4's
`get_contents().get_data()` and `extract_text()`. The generated files stay
outside the fixture inventory.

## Local limits and errors

- `Limits.document`, `object` and `tree` default to the component limits. They bound
  revisions, rows and cross-reference stream bytes, each object parse (including indirect lengths), and the full
  traversal respectively. `lookups` permits 1,000,000 adapter requests across opening.
  `hops` permits 32 per indirect field chain. Callers should cap the input before
  allocating the file and lower the per-object window and other limits as needed.
- Each `DecodeLimits` permits 4,096 stream occurrences and 64 MiB of encoded data in total.
  Each occurrence uses one bounded stream load and up to one bounded
  `follow` call each for indirect `/F` and enabled indirect `/Filter` resolution.
  All use the same per-object limits and index. The filter defaults
  permit eight stages per stream and 16 MiB per intermediate stage. The **final**
  16 MiB output allowance is shared by all streams, including unfiltered bytes.
  Repetition spends the same allowances again. Callers processing multiple pages
  control their own total work and retained results.
- `Document`, `Object` and `Pages` retain the respective typed failures. `Object`
  includes the requested identity. `PageIndex`, `StreamLimit` and `EncodedLimit`
  identify selection failures. `External(id)` rejects a non-null `/F` before decoding.
  Direct null, indirectly null and undefined targets count as absent. A cycle or
  loader failure while resolving `/F` returns `Object` with the requested reference.
  `Decode(id, error)` preserves filter errors, including output exhaustion and
  unresolved indirect filter metadata. Only the selected page's payloads are decoded.

The [nested example](../tests/specification/reader_tests.blood) uses the original
redistributable [page fragments](../tests/specification/page_tree.txt) in the same
in-memory envelope as the [pypdf reference](../tests/differential/page_tree.py).
The [two-page generator](../fixtures/synthetic/reader.blood), incremental update and
browser variants are original synthetic exercises redistributable with Visceral.
See the [finite check](../tests/verification/README.md#file-reader-refinement) and
[generated binary cases](../tests/fuzz/reader_tests.blood) for their bounds.
