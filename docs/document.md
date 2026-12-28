# Loading a classic PDF

[Blood loader](../src/document.blood) · ISO 32000-1 §§7.5.2–7.5.6

Pass the original file bytes and a [byte reader](specification.md#dictionaries-and-references)
to `visceral.document.load`. A successful call returns a complete index, including object zero
and free entries. Positions count from byte zero. No partial index escapes on failure.

```blood
let doc = visceral.document.load(file, reader, .{ entries: 100000, revisions: 32 })?
let catalog = visceral.resolver.Index.lookup(doc.index, doc.root.object)?
```

`root` is a checked `visceral.resolver.Reference`. Pass `doc.index` and that reference to
[the resolver](specification.md#indirect-objects) with a body reader to load the catalog.
`header_minor` is the digit in the first line. A catalog may override the effective version.
`size` counts current entries, `revisions` includes the initial file and `trailer_end`
points just past the newest trailer’s closing `>>`.

## What the loader checks

1. Require an exact `%PDF-1.0` through `%PDF-1.7` header line. Use
   [the section reader](specification.md#classic-cross-reference-sections) for `startxref`,
   absolute offsets, rows and the latest dictionary boundary.
2. Parse each trailer with `visceral.objects.read`. Only direct, decoded keys in that dictionary
   count. Null means absent. Require a positive integer `/Size` and an indirect `/Root`.
   `Bare {}` handles plain names. Supply a reader for escaped names and strings such as `/ID`.
   An unavailable decoder produces `ReaderUnavailable`.
3. Follow a direct, positive integer `/Prev` to a strictly earlier section. Table 15’s wording about
   an indirect reference conflicts with the integer type and the direct offsets used in the
   incremental examples. This reader accepts the direct byte offset. A backward step prevents
   cycles. Check the old trailer’s own `startxref`, address and `%%EOF` before newer body bytes.
4. The initial section has one subsection starting at zero. Each update covers every added number
   and may omit unchanged rows. With distinct numbers already checked, counting rows in the new
   interval proves coverage without walking a claimed size. Shrinkage, a row equal to `/Size`
   and free links outside the range fail. Numbers greater than `/Size` are ignored per Table 15.
5. Keep the first row seen for each number, even a free row. Check every revision’s root against
   its own live generation. Check the object number, generation and `obj` keyword at each in-use
   address with `visceral.resolver.header_end`. Deleting a live object increments its generation.
   Replacements, reuse and relinking free rows retain the stored generation. A number added
   beyond the previous table must start at generation zero, whether live or free for reuse.
   Generation 65,535 is reserved for permanently free entries. Standalone tables have no
   history against which to check previously reused numbers.

**Local limits.** The defaults allow 128 revisions and 1,000,000 rows in total, counting
superseded rows too. `nodes` (256) and `bytes` (4,096) cap the reusable trailer scratch space
in nodes and decoded bytes. `header_bytes` (1,024) bounds each header check, including its
token boundary, and the lookback for a comment on that line. Exceeding a limit returns `Limit`.
Index and history storage grows with rows read. No allocation uses `/Size` or the largest object number.
Expected time is linear in examined syntax and rows with fixed reader and header limits.

**Scope.** Each update’s in-use addresses must point into its appended body. An earlier percent
on the same line as an indexed header is conservatively rejected. Linearized layouts, repair,
full free-list auditing, payload boundaries and catalog semantics are outside this check.
A matching header embedded in stream data can require body parsing to disambiguate.
The loader does not scan every payload for binary bytes or verify the binary comment convention.
A non-null `/Encrypt` fails with `UnsupportedEncrypted`, a non-null `/XRefStm` with
`UnsupportedHybrid`, and an indirect `/Type /XRef` dictionary followed by a stream opener
with `UnsupportedStream`. Stream rows and encrypted content require separate support.

## Three revisions

The [in-memory test](../tests/specification/document_tests.blood) extends the redistributable
synthetic greeting twice. The first update adds `6 0 obj\n42\nendobj\n` at byte 624.
The second replaces object 1 at byte 735 and frees object 6. The final 921-byte file has sections
at 784, 642 and 441, seven current entries, root `1 0 R` and trailer end 900.
The [pypdf check](../tests/differential/reference.py) agrees on the new catalog and generation-one
free entry. It also retains generation zero’s old address for 6. The current Visceral index
returns `Null(Free)` for the old reference, as required by §§7.5.4 and 7.5.6.

## Initial generation

Adding a catalog as object 6 to the six-entry greeting yields a 766-byte file with
`/Root 6 0 R`, an address of 624 and trailer end 745. Giving the header, row and root the
same generation 42 instead produces a superficially consistent 768-byte file.
The [reference check](../tests/differential/reference.py) records that pypdf 6.21.4 accepts
both. Under §7.5.4 the new number has no preceding generation to reuse. The loader returns
`Identity` for 42. A reused free entry is checked against its actual generation.

The same rule applies when one update adds a free entry for object 6 and the next reuses
it at byte 741. The valid generation-zero file has three revisions and trailer end 886.
pypdf also follows the generation-42 address in the 909-byte variant. The loader rejects
that history at the first appearance of 6, even if the last revision matches the free row.

The suffixes, [generated histories](../tests/fuzz/document_tests.blood), malformed layouts and
[benchmark](../benchmarks/features/document.blood) are original synthetic inputs redistributable
with Visceral. The [finite check](../tests/verification/README.md#document-refinement) exercises
a separate two-revision domain.
