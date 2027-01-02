# Cross-reference streams

ISO 32000-1 §§7.5.5 and 7.5.8.2–3, Tables 15, 17 and 18. This original synthetic fragment and the
other xref stream examples may be redistributed with Visceral. They describe one
section of an index, outside the page instruction inventory.

Given the dictionary below and exactly 15 decoded bytes, read three rows in
subsection order. The cursor ends at byte 15. On error discard the output.

    <</Type/XRef/Size 12/W[1 2 2]/Index[0 1 7 2]/Length 15>>

| Decoded bytes | Range | Object | Location |
| --- | --- | ---: | --- |
| 00 00 00 ff ff | [0,5) | 0 | Free, next 0, generation 65535 |
| 01 12 34 00 04 | [5,10) | 7 | File byte 4660, generation 4 |
| 02 00 03 00 02 | [10,15) | 8 | Object stream 3, index 2, implicit generation 0 |

For original PDF bytes, [load the document](document.md#cross-reference-streams)
to frame and decode the stream, validate the self-entry and merge revisions.

## Read a section

Use [`visceral.xref_streams.read(nodes, bytes, dictionary, data, mut rows)`](../src/xref_streams.blood).
Pass the successful [object parse](specification.md#dictionaries-and-references),
its decoded name bytes and the dictionary node index. For a root dictionary use 0.
Pass the exact decoded payload separately, without framing or a trailing line break.
The caller limits encoded and decoded bytes and supplies the row buffer.

Success returns `Parsed { size, count, width }`. Only `rows[..count]` belongs to the
section. Row `i` occupies decoded bytes `[i * width, (i + 1) * width)`.
The reader consumes the complete slice without maintaining an external cursor.
It allocates no storage. Large gaps in object numbers cost no output slots.
Never size the buffer from an untrusted `/Size`. Bound the number of rows by
a local limit and the available decoded bytes. Each row consumes at least one byte.

- Require the name `/Type /XRef`, a positive integer `/Size` and exactly three
  nonnegative integers in `/W`. All these values and the elements of `/W`
  and `/Index` must be direct. Names use the object's decoded bytes.
- Read unsigned big-endian fields. This implementation supports up to eight
  bytes per field and rejects zero total width. An omitted type means 1.
  A missing type 1 generation defaults to zero. For other omitted numeric
  fields Visceral uses zero as in pypdf, then checks the resulting row.
- A missing or null `/Index` means `[0 Size]`. Require nonempty, ordered,
  disjoint subsections. Each pair contains a starting object number and a
  positive count. Keep only objects in `[0, Size)`. Out-of-range entries consume
  their full byte width and participate in ordering and truncation checks.
  They never use output space. Since subsections are ordered, omitted entries
  form a suffix, so `count * width` can be less than the input length.
  The loader still applies the latest trailer size after merging revisions.
- Check the range, byte arithmetic, available bytes and output capacity before
  each subsection. Errors distinguish dictionary fields, invalid entries,
  byte-count overflow, truncation, extra data and insufficient output space.
  A failure can leave earlier rows in the buffer. Discard all rows on error.

## Use a row

Merge revisions by object number **before** calling `resolver_entry(row)`.
An unknown type produces `Null { kind }` and still shadows an older definition.
The bridge returns `None` for null and the object-zero free-list head.
Free entries retain their next-free number in the row. For positive object
numbers the bridge maps free and in-use entries to [resolver entries](specification.md#indirect-objects).
A compressed location holds the object stream number and zero-based index.
Both object and stream have implicit generation zero. Conversion preserves
`Compressed { stream, index }`. Use [resolver.load](indexed-objects.md#compressed-members)
with the current index to read the selected value.
For a prepared table, pass the original row to [table.lookup](object-streams.md#select-a-member).

In `read`, object zero must be free with generation 65,535 (§7.5.4).
Free links must be below `/Size`. Generations fit 16 bits and 65,535 is reserved
for free entries. A compressed object must name another positive object below
`/Size`. The file reader checks offset bounds and framing when resolving an object.
Checking the complete free list, verifying the stream and its index, applying
trailer rules and following `/Prev` require other layers. The caller owns the
direct filter parameters, encryption restrictions and decompression.

The [reference check](../tests/differential/reference.py) uses pypdf 6.21.4
to check the two live locations and the omitted type and generation defaults.
pypdf consumes free entries without retaining their links. Strict pypdf rejects
unknown types. The [Blood cases](../tests/specification/xref_stream_tests.blood)
check the null interpretation from §7.5.8.3 directly. [Generated cases](../tests/fuzz/xref_stream_tests.blood)
vary field widths, sparse object numbers, values and payload lengths.

## Compact object zero

PyMuPDF 1.26.7 (MuPDF 1.26.12) produced a one-byte generation of 255
when saving 1, 2 and 12 blank pages with `tobytes(use_objstms=1)`, both
with and without deflate. pypdf 6.21.4 decoded the same six leading bytes
in all six streams. The reference test checks the payload and both live
locations below. Blood checks the free entry that pypdf discards.

ISO 32000-1 §7.5.8.3 Table 18 maps type 0 to the
free list. It gives no shorter equivalent for the generation required by
§7.5.4. Strict `read` rejects this input with `Entry`.

For this compatibility exception, call `read_with_compact_object_zero` with
the same arguments. Object 0 must be free with generation 255.
Only the three layouts below qualify. The stored generation stays 255,
the row retains the actual next object and `resolver_entry` returns `None`.

A zero link retains its previous behaviour. For a nonzero link, follow
the free rows until the tail returns to zero (§7.5.4). The number visited
must equal the number of positive free rows. A repeated number cannot lead
back to zero, so that count also bounds the walk. Reject a missing, live,
compressed or null target, cycle or disconnected free row with `Entry`.
Dense rows use direct indexing. Sparse rows use binary search by object
number. An update with `/Prev` can inherit an omitted target. In that case
the section check stops at the gap and [document loading](document.md#cross-reference-streams)
checks the effective chain at each revision.

TeX Live documentation includes two- and three-byte offsets. In each original,
redistributable example, use `<</Type/XRef/Size 12/W[1 n 1]/Index[0 3]/Length L>>`
with the indicated integers for `n` and `L`. The three rows give the same
locations. The cursor at success is exactly `L` bytes into the decoded payload.

| n | L | Free object 0 | Object 1 at byte 16 | Object 2 in stream 5, slot 1 |
| ---: | ---: | --- | --- | --- |
| 2 | 12 | 00 0000 ff | 01 0010 00 | 02 0005 01 |
| 3 | 15 | 00 000000 ff | 01 000010 00 | 02 000005 01 |
| 4 | 18 | 00 00000000 ff | 01 00000010 00 | 02 00000005 01 |

For a linked example use `<</Type/XRef/Size 70000/W[1 3 1]/Index[0 1 7 1 65536 1]>>`
with `00 010000 ff 00 000000 01 00 000007 00`. The three rows at decoded
offsets 0, 5 and 10 form the chain 0 → 65536 → 7 → 0. Success consumes
15 bytes. Changing the last link to 0 strands object 7 and fails.

The [document loader](document.md#cross-reference-streams) can establish
that a stream is the complete initial index. Its compact option then
permits a zero-generation head with four-byte offsets only when the head
links to a validated free row. Standalone section reads retain their
generation check.

Discard the output on any error. For original file bytes use the
[file reader option](file-reader.md#compact-object-zero) or the
[offline inspector](../playground/README.md#inspect-bytes).

## Linearized main stream

In a [linearized stream pair](document.md#linearized-streams), some writers
encode the free head entirely as zero. This differs from the generation
required by §7.5.4. Both ordinary section readers reject that head. For the
low range only, `read_linearized_main` accepts it with `/W [1 n g]` where
`n` is 2 or 3 and `g` is 0 or 1. It retains generation zero. Require a zero
link, the complete low range and no other free rows. The document loader
requires both linearization and compact heads to enable this exception.
It checks the two sections together before returning an index.

## Entries beyond the declared size

With `/Size 4 /W[1 1 1] /Index[1 1 5 1]` and `01 11 00 01 22 00`, consume
all six bytes and retain only object 1 at offset 17, generation zero. The
[pypdf 6.21.4 binary reader](../tests/differential/reference.py) also stores
object 5 at offset 34 in its internal index. Table 17 gives `/Size` the same
meaning as in the trailer. Table 15 requires ignoring objects above this
value. Since the highest valid number is `Size - 1`, Visceral also omits
object number `Size` itself. A truncated second row still fails the section.
