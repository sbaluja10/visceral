# Loading a PDF

[Blood loader](../src/document.blood) · ISO 32000-1 §§7.5.2–7.5.8

Pass the original file bytes and a [byte reader](specification.md#dictionaries-and-references)
to `visceral.document.load`. A successful call returns a complete index, including object zero
and free entries. Positions count from byte zero. No partial index escapes on failure.

```blood
let doc = visceral.document.load(file, reader, .{ entries: 100000, revisions: 32 })?
let catalog = visceral.resolver.load(file, doc.index, doc.root, .{})?
```

`root` is a checked `visceral.resolver.Reference`. Pass `doc.index` and that reference to
[the indexed loader](indexed-objects.md) to read either a physical or compressed catalog.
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
4. The initial classic section has one subsection starting at zero. Each update covers every added number
   and may omit unchanged rows. With distinct numbers already checked, counting rows in the new
   interval proves coverage without walking a claimed size. Shrinkage, a row equal to `/Size`
   and free links outside the range fail in classic sections. Numbers greater than `/Size` are ignored per Table 15.
5. Keep the first row seen for each number, even a free row. Check every revision’s root against
   its own live generation. Check the object number, generation and `obj` keyword at each in-use
   address with `visceral.resolver.header_end`. Deleting a live object increments its generation.
   Replacements, reuse and relinking free rows retain the stored generation. A number added
   beyond the previous table must start at generation zero, whether live or free for reuse.
   Generation 65,535 is reserved for permanently free entries. Standalone tables have no
   history against which to check previously reused numbers.

**Text extraction compatibility.** With `allow_xref_after_endobj`, a final classic
table may start on the line ending the last object (§§7.5.4–5). The only preceding
token on the line must be `endobj` followed by spaces or tabs. Keep the original
`startxref` offset and all row and trailer checks. Comments, other tokens and
historical table lookups receive no exception. The option defaults to off.

### Saved indexes and reserved numbers

For a [saved index](../src/document_history.blood), keep the latest trailer,
root and entries, including deletions. A classic update can follow the
validated empty hybrid overlay or a pair of linearized tables. A stream
update can follow a pair of linearized streams. The usual opt-ins apply.
The original `/L` must delimit a complete revision whose `startxref` matches
the oldest update’s `/Prev`. A rewritten ordinary file can retain a stale
parameter dictionary. An offset inside a body cannot establish a revision.
The loader checks the original physical layout, charges both parts against
the remaining limits and applies generation and root checks across the join.
The saved page tree can differ from the original, so the reader applies the
original `/N` and `/O` assertions only to an unsaved file.

The [whole-document profile](../src/document_text.blood) enables these
bounded compatibility rules. Each option defaults to off in the loader.

- `allow_joined_footer` accepts a classic update whose first indexed
  object starts immediately after the preceding complete `%%EOF`. Verify
  the historical footer, offset, object number and generation. Only the
  matching entry carries this boundary into resolution. This also applies
  after a checked empty hybrid overlay.
- `allow_leading_lf` accepts a standalone dense classic table when every
  object address includes a separating LF and the first LF directly follows
  the header line. Advance all live addresses together and validate each
  header. Mixed conventions fail.
- `allow_compact_object_zero` also permits an all-zero object zero in a
  complete initial stream with `/W [1 n 2]` for n equal to 2 or 3. Every
  other row must be in use or compressed.
- `allow_sparse_additions` fills gaps in newly allocated numbers. A classic
  update must be the final save with sorted live entries and its highest
  row present. Each gap consumes one entry and the number of gaps cannot
  exceed the physical row count. In compact stream histories a new all-zero
  slot must stay free and unlinked.
- With `allow_compact_object_zero` as well, [multiple stream updates](../tests/specification/saved_stream_tests.blood)
  may leave gaps above the previous highest number. Require an ordinary
  history with an empty generation-zero head. Each sparse update has only
  live generation-zero rows and its highest number points to its own
  cross-reference stream. A compressed entry needs a direct owner in that
  save before the index. Check every header and every revision’s root as
  usual. Each gap consumes one entry and the number of gaps per save cannot
  exceed its physical row count. An omitted number resolves as free. It
  cannot become a later entry, root or [object stream owner](../tests/specification/saved_stream_guard_tests.blood).
- `allow_zero_offset_placeholders` treats a zero address at generation zero
  as unavailable in the initial classic table or an initial ordinary stream
  with a standard empty head. Later revisions cannot activate that slot.
  In a saved classic history with such placeholders, all non-head free rows
  in the original table must be unlinked and remain unchanged.
- `allow_retired_xref_stream` accepts a standalone stream with a standard
  empty head, live intervening rows and a retired final row. Its generation-zero
  header must match the final object number at `startxref`. The row stays free.
- `allow_omitted_xref_stream` together with `allow_compact_object_zero`
  covers an initial stream with widths `[1 3 0]` or `[1 4 0]`, one explicit
  `/Index [0 n]`, `/Size n+1` and no previous section. Object zero must be
  all zeros. All other rows must point directly to earlier bodies. The
  loader charges an extra entry and checks the generation-zero header
  for object n exactly at the section offset. That object cannot serve
  as the catalog. Later saves can inherit the validated index. See the
  [standalone and updated files](../tests/specification/omitted_xref_tests.blood).
- `allow_linearized_padding` accepts a consecutive live range ending at the
  primary hint, then a final all-zero slot. Charge any intervening gap against
  the row budget and bound it by the front row count. A compact update may
  reserve new unlinked zero slots or retire the terminal slot at generation
  one. None may supply an object body.
- With padding enabled, `allow_compact_retirement` also permits a single
  unlinked deletion of a live generation-zero member or a reverse chain
  over the whole reserved suffix in one save. The chain must end at zero.
  Changes to object zero, repeated deletions and reuse are rejected.
- `allow_absolute_hint_end` permits the second primary hint value in a paired
  stream index to equal the independently parsed end of the hint object plus
  one line ending. The loader still checks the stream extent and `/S`.

See the [saved greeting and boundary cases](../tests/specification/saved_index_tests.blood)
and [compact stream tests](../tests/specification/index_compatibility_tests.blood).

**Local limits.** The defaults allow 128 revisions and 1,000,000 rows in total, counting
superseded rows too. `nodes` (256) and `bytes` (4,096) cap the reusable trailer scratch space
in nodes and decoded bytes. `header_bytes` (1,024) bounds each header check, including its
token boundary, and the lookback for a comment on that line. Exceeding a limit returns `Limit`.
Index and history storage grows with rows read. No allocation uses `/Size` or the largest object number.
Expected time is linear in examined syntax and rows with fixed reader and header limits.

**Scope.** Each update’s in-use addresses must point into its appended body. An earlier percent
on the same line as an indexed header is conservatively rejected. By default, linearized layouts, repair,
free-list auditing outside the linked compact exception, payload boundaries and catalog semantics are outside this check.
A matching header embedded in stream data can require body parsing to disambiguate.
The loader does not scan every payload for binary bytes or verify the binary comment convention.
A non-null `/Encrypt` fails with `UnsupportedEncrypted`. By default a non-null
`/XRefStm` fails with `UnsupportedHybrid`.

The document text profile enables `allow_oversized_head` for a complete
initial classic table. The exact empty head `0000000000 65536 f` is treated
as retired generation 65535. ISO 32000-1 §7.5.4 requires 65535. All other
rows in this table must be live at generation zero. Later revisions may
replace live objects but may never edit the free list or reserve gaps.
The strict section and document readers reject the malformed generation.

## Hybrid indexes

Set `allow_hybrid: true` in `document.Limits` or `reader.Limits.document`
to accept the following PDF 1.5–1.7 subset of §7.5.8.4. The
[loader](../src/document_hybrid.blood) follows the final classic table, its
`/XRefStm` stream and its `/Prev` table in that order of precedence.
The basic profile requires an empty final table (`0 0`). It must immediately follow
the original table’s complete footer. Both trailers have the same size and
both repeat the stream’s root, optional info reference and exact ID pair.

The original table covers all numbers and indexes the final object, the
cross-reference stream itself. That stream ends just before the table.
This profile accepts the spelling where the stream’s own `/Size` is one
smaller than the trailers’ size. It covers every number below its own object
number. The original table must supply that one remaining row at exactly
`/XRefStm`. Neither table can be sparse. This is a local compatibility
rule for a stream indexed only by the classic table.

Both views agree on visible in-use rows, including the root. Old free rows
form an ascending chain of generation 65535 placeholders for hidden object
streams and members. These placeholders are distinct from deletion and
reuse in incremental histories. The stream’s zero row must be unlinked
with generation 65535. All live generations are zero. The loader walks
the entire physical body with the configured object bounds, checks owner
type, member count and unique slots, and charges both sets of rows and the
encoded and decoded stream bytes. The resolver checks each requested member
against its object stream. Index validation does not certify every semantic
visibility requirement for legacy readers. Later classic updates use the [saved index rules](#saved-indexes-and-reserved-numbers).
Arbitrary mixed histories and encryption remain unsupported.

The whole-document profile adds two [tested compatibility options](../tests/specification/hybrid_tests.blood).
Both require `allow_hybrid` and default to off.

- `allow_disjoint_hybrid` accepts a sparse original table and a supplement
  containing only compressed members. Their sorted union must cover every
  number exactly once. The table indexes the stream itself. The supplement
  uses the same size and supplies no root, info or ID. A stream length may
  refer to the immediately following indexed integer. The physical walk
  checks that adjacency even when object numbers differ. At most one extra
  line ending may separate the original footer from the empty update.
- `allow_paired_updates` accepts an incremental pair whose outer table
  contains only the empty free-list head. Its `/Prev` points to an adjacent
  classic trailer without an intervening footer. That table points to the
  prior save. The supplement replaces retired rows, repeats visible owner
  addresses and indexes itself. Over a validated linearized base, an empty
  outer table may instead use a complete descending chain of retired rows
  for hidden members, owners and the stream. The base length and previous
  offset must identify the original revision.

Charge both tables, all supplementary rows and the stream budgets.
Check matching trailer metadata, new owners, unique slots, member counts
and the physical extent of every indexed body in the save. A compressed
member cannot reuse a previously free number. Neither option permits
arbitrary mixing of table and stream histories.

The original, redistributable [hybrid greeting](../fixtures/synthetic/hello-hybrid.pdf)
reuses the project’s greeting through byte 440. Its owner at 441 holds
integer 42 as object 7 in slot 0. The stream at 518 repeats the live
addresses and supplies 6 and 7 over retired rows. The main table at
643 and empty update at 883 produce nine rows and two revisions. The
newest dictionary ends at 943. Page content is unchanged at [379, 423).

Adding `/Info null` after the supplemental `/Length 40` is equivalent to
omission under §7.3.9. The two tables then start at 653 and 893, the newest
dictionary ends at 953 and the 974-byte file still resolves object 7 to 42.
This rule also applies to optional entries in a linearized main stream.
The dictionary reader checks duplicates and charges storage before this
comparison. Required entries must still have valid values.

## Linearized classic tables

For a PDF 1.1–1.7 base revision, set `allow_linearized: true` in
`document.Limits` or `reader.Limits.document`. The [loader](../src/document_linearized.blood)
accepts a subset of ISO 32000-1 Annex F.3.1, F.3.3–4, F.3.6 and F.3.11. It uses the same final
`startxref` address as the strict reader. It never scans for replacement tables.

* The first indirect object is a direct-valued parameter dictionary within the
  first 1,024 bytes. With `allow_linearized_final_eol`, the complete
  `%%EOF` can lack its last EOL byte if `/L` exceeds the file length by
  exactly one. One extra CRLF after a terminated footer is also acceptable
  if the original terminated length equals `/L`. Never scan for an earlier
  footer. Otherwise require exact length. Require numeric version 1 (including an exact real such as `1.0`), one primary
  hint stream and page number zero. The primary hint stream must end at or
  before `/E`. The alternate placement after the first-page section permitted
  by F.3.6 is unsupported. Check the hint stream’s framing, extent,
  direct dictionary values and nonnegative shared table offset `/S`.
  The reader never interprets the binary hint tables or uses them for extraction.
* The first-page table contains one contiguous run of live rows. Its trailer
  supplies the catalog, combined size and forward `/Prev`. Require a dummy
  `startxref` of zero and a complete `%%EOF` line. The main table starts at
  `/Prev`. Its first entry follows the whitespace at `/T`. Only object zero
  may be free, with generation 65535 and link zero. Other generations must be zero.
  Its single subsection exactly fills the lower range. Both tables share the row
  budget and count as one revision. The main trailer contains only `/Size`,
  with an exception for an identical copy of the front `/ID` array.
  Direct null values in optional entries are absent (§7.3.9), including
  when a later save references this pair of tables. Physical entries still
  count toward the node budget and duplicate keys are rejected.
  With `allow_xref_after_endobj`, both tables can follow a bare `endobj` on
  the same line. The low trailer may repeat the exact `/Root` and `/Info`
  references. If `/E` is immediately after `endobj` and before its EOL,
  consume that one EOL and require the first low row there.
* The reader walks both bodies in physical order, split at `/E` after an EOL.
  Every object must match a row and parse under the existing per-object scratch
  limits for objects following an index. With `allow_linearized_lengths`,
  a standalone pair of classic tables can reference an integer length in
  either adjacent numbered live row in the same section. No alias, packed
  length or cross-revision lookup is allowed. A hint with this layout must
  be followed immediately by its length object and `/H` must cover both
  objects through the final EOL. A first low row containing a page may
  start before `/E` if it ends exactly at `/E` and the next row starts
  there. The walker checks both physical bodies against the tables.
  Extra bodies, overflow hints and mixed table and stream updates are
  unsupported.
  Opening the page tree also checks `/N` and the first page identity `/O`.

[hello-linearized.pdf](../fixtures/synthetic/hello-linearized.pdf) is the project's
redistributable greeting rewritten with `qpdf --linearize --deterministic-id --stream-data=preserve`.
The first table starts at 216 and the front dictionary ends at 481. The main table
at 1046 supplies objects 0 and 1. Strict pypdf agrees on all seven live offsets,
catalog 3 and page 5. Object 7 contains the unchanged greeting at [926, 970).
This writer repeats the file ID and numbers the primary hint stream 4.
Table F.1 puts `/T` at byte 1054, the whitespace before row zero. Some
writers give the first digit of that row. Set `allow_linearized_row_start: true`
alongside `allow_linearized` to accept this nonstandard spelling. The
[compatibility case](../tests/specification/linearized_tests.blood) changes
only byte 86 from `4` to `5`. Strict pypdf agrees on the same live offsets.
The reader obtains byte 1055 from the table at `/Prev`, checks the complete
free row and compares its exact address with `/T`. Values 1053 and 1056
fail with `Malformed`. Neither option uses `/T` to locate a table.

Both the [smaller index exercise](../fixtures/synthetic/linearized.blood)
and its mutations are original and redistributable. Its hint byte exercises
framing only.

## Linearized streams

For PDF 1.5–1.7, `allow_linearized` also accepts two cross-reference streams.
Sections F.3.4 and F.3.11 permit the stream form of the same split. The final
`startxref` names the front object. Its forward `/Prev` names the main object.
Both streams must index their own headers. The front dummy footer may be
absent. Require one contiguous range per section, no ignored rows, exact
combined size and one shared budget for rows, encoded bytes and decoded
bytes. The [parameter and body checks](#linearized-classic-tables) still apply.

The parameter object, catalog and page dictionaries must be uncompressed
(F.3.1). Packed entries occupy the highest numbers of each range, allowing
a primary hint at the end of the first-page section. Each object stream must be in
the same section as its members and declare exactly their count. Slots must
be unique and cover zero through `/N - 1`. The indexed loader checks member
numbers and values when resolving each request. Opening the page tree checks
all page locations, the first page and the total page count.

Table F.1 specifies `/T` at the main stream object. The opt-in also accepts
the immediately preceding EOL byte used by qpdf. The independently checked
`/Prev` remains the only source of the address. The main dictionary may
repeat an identical `/ID` array or the same `/Root` or `/Info` reference.
Conflicting values, another `/Prev`, mixed layouts and encryption fail.
An [all-zero free head](xref-streams.md#linearized-main-stream) additionally
requires `allow_compact_object_zero`. An all-zero head with four-byte offsets
and a one-byte generation also needs `allow_four_byte_main`.

[hello-linearized-stream.pdf](../fixtures/synthetic/hello-linearized-stream.pdf)
is the same redistributable greeting rewritten by qpdf 11.9.0 with
`--linearize --deterministic-id --object-streams=generate --stream-data=preserve`.
In 1,319 bytes, object 3 at 216 indexes the high range and its dictionary
ends at 404. Object 1 at 1112 indexes rows 0 and 1 with `/T 1111`. The two
payloads total 44 bytes. [Strict pypdf](../tests/differential/reference.py)
agrees on catalog 4, page 6, all eight live addresses and objects 9 and 10
in slots 0 and 1 of object stream 8. Content object 7 still gives
`Hello, Blood!` from [836, 880). The [smaller stream exercises](../fixtures/synthetic/linearized.blood)
are original redistributable index examples with opaque hint bytes.

## Cross-reference streams

For PDF 1.5 through 1.7 the [stream loader](../src/document_stream.blood) accepts an
indirect `/Type /XRef` object at the exact `startxref` offset. Each such section must
index its own header with the same number, generation and byte address. The stream
itself cannot serve as the catalog. `trailer_end` still points just after the
dictionary. The loader checks `endstream`, `endobj` and the matching footer
separately, including in every older revision.

Object zero normally requires generation 65,535 (§7.5.4). To accept the
[compact free head](xref-streams.md#compact-object-zero), pass
`.{ allow_compact_object_zero: true }` to `document.load` or set the
[nested option on open](file-reader.md#compact-object-zero). This selects
`read_initial` for ordinary sections after bounded decoding. Paired and
hybrid sections use separate checks.
An invalid head returns `Malformed`. The loader never retries a failed strict read.

A complete initial stream with a zero-generation compact head and two-
or three-byte offsets can use an all-ones next field for an empty list only if it lies outside `/Size` and all
other rows are live. The compact head option is required.

The same dense zero-generation layout can contain disjoint free lists.
Require each nonzero link to name a free row with no other predecessor.
Every list must terminate at zero. An isolated row must have generation zero.
Keep all free rows unavailable and reject changes to their links or reuse.
This fallback uses one byte per row and two linear passes over the index.

With `/W [1 4 1]`, a zero-generation head in a dense initial stream must
point to a free row. Neither an empty head nor an all-ones sentinel
qualifies. The same disjoint-list and revision checks apply.

For a generation-255 linked compact head, the initial section must contain the complete
chain. The loader saves free links and possible reuses from updates during
the backward merge. It replays these changes in file order against the
initial free rows. Each effective list must end at zero and cover every
free row, except that retired entries with generation 65,535 and next 0
may stand alone (§7.5.4). A later repair cannot hide a broken revision.
After a nonempty list, clearing the head requires removing all remaining
reusable rows. Until the first nonempty list, revisions with a zero head
retain the previous unlinked policy.

History storage is bounded by the charged row count. Each update that can
change the list costs at most one walk of its effective free entries.
Generation, root, packed object and address checks still apply separately.

Ordinary objects can precede or follow the stream (§7.5.8.1). For the latter,
walk from the closing `endobj` to the footer in physical order. Each object must
start at an indexed address and consume one complete wrapper. Use the
[indexed loader](indexed-objects.md) with the same node and decoded dictionary
byte limits and one hop. This requires direct lengths for these intervening
streams. An indirect length returns `UnsupportedStream`. This extra check keeps
a stale footer, unindexed object or header inside the payload from being skipped.

- Require direct `/Length`, `/Type`, `/Size`, `/W`, optional `/Index` and optional
  `/Prev`. Keep `/Root` indirect. Use the [filter reader](specification.md#filter-chains)
  with at most one direct filter and direct parameters. Unfiltered, Flate and ASCII85
  use the same [row reader](xref-streams.md). Never search for a marker inside a payload.
- `encoded` and `decoded` default to 32 MiB each, in aggregate across all revisions.
  The remaining row count and validated width also cap the decoder. Charge even the
  [ignored suffix at or beyond Size](xref-streams.md#entries-beyond-the-declared-size).
  Allocate row storage from the resulting byte count and width. Disjoint ranges and
  the shared coverage check require every new number in the effective index.
- Follow stream-only histories under the same backward, generation, address and
  root rules as classic tables. Mixed histories and ordinary stream trailers containing `/XRefStm` return
  `UnsupportedHybrid`. Earlier versions, external payloads, empty encoded streams,
  unsupported filters and unknown row kinds return `UnsupportedStream` even in history.
- A type 2 row is a live generation-zero entry. Merge it by object number before
  [looking up a member](indexed-objects.md#compressed-members). Discovery checks
  the owner number against the section size. Loading the object checks the current
  owner, stream dictionary, payload and member identity. An unrequested object
  stream can remain unread.

### Reusing object numbers

ISO 32000-1 §7.5.7, printed page 47, requires generation zero for both the
member and its object stream. A number taken from the free list can only
be reused for an ordinary uncompressed object. Generation zero alone does
not establish that a number is fresh.

The backward merge remembers both numbers of every type 2 row that can
have earlier history. At an older free-to-live transition either number
causes `Identity`, even if intervening revisions omitted the row or replaced
a live value. A later deletion does not invalidate an earlier legal use.
Live replacements and ordinary reuse still follow the generation rules.
This check applies with either object-zero policy. The set grows with the
rows read and requires no additional stream decoding or lookups in the file.

A type 1 entry alone cannot identify a stream's type. The winning physical
entry carries `reused` when an earlier free row proves reuse. If a direct
[body read](indexed-objects.md#compressed-members) identifies an `/ObjStm`
that was reused or has nonzero generation, it fails with `Resolve(.InvalidEntry)`
even without a current type 2 row. Unreferenced payloads remain lazy.

[hello-reuse.pdf](../fixtures/synthetic/hello-reuse.pdf) preserves the first
441 bytes of the redistributable greeting. The two new revisions, generated
[histories](../fixtures/synthetic/reuse.blood) and their tests are original
synthetic examples redistributable with Visceral. The first stream at 477
lists live objects 7 and 8 and free object 9. The update at 759 replaces
7 with an object stream and 8 with its catalog at slot zero. It reuses 9
for the ordinary integer `/Length` 33. File [690,723) holds the owner
payload, decoded [4,33) holds the catalog and page content stays at
[379,423). The row for 8 at [862,867) is `02 0007 0000`.

The [negative tests](../tests/specification/reuse_tests.blood) change only
the first revision, replacing 7 or 8 with a comment and linking its free
row from object zero to 9. [Strict pypdf](../tests/differential/reference.py)
6.21.4 still returns the greeting from both files. Blood rejects them under
§7.5.7 before any page or partial index escapes.

### One complete file

[hello-xref.pdf](../fixtures/synthetic/hello-xref.pdf) reuses bytes 0–440 of the
redistributable greeting. Its original synthetic suffix is redistributable with Visceral.
Object 6 starts at 441, the dictionary ends at 529 and zlib bytes [537, 572) expand
to seven five-byte rows with `/W [1 2 2]`.

```text
000000ffff 01000f0000 0100400000 0100790000 0100fa0000 01015b0000 0101b90000
```

After free object zero, generation-zero objects 1–6 start at 15, 64, 121, 250,
347 and 441. The [Blood test](../tests/specification/document_stream_tests.blood)
and [strict pypdf check](../tests/differential/reference.py) find catalog `1 0 R`,
page 3 and the original 44 content bytes. The [whole-file workload](../benchmarks/documents/)
also walks the page tree and checks all five instructions. The in-memory updates,
[generated files](../tests/fuzz/document_stream_tests.blood) and focused benchmark
are original synthetic examples under the same redistribution terms.

A second in-memory layout puts the raw rows at [90, 125) in a 588-byte file.
Object 6 begins at 15, the dictionary ends at 82 and objects 1–5 follow at
143, 192, 249, 378 and 475. Both readers recover the original page. The Blood
test also appends a revision inheriting the forward catalog.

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
