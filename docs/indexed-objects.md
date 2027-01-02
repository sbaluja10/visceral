# Loading indexed PDF objects

[ISO 32000-1 §§7.3.4–10, 7.5.4](specification.md) define the value syntax,
stream extent and reference semantics. Supply file bytes, a current
[`visceral.resolver.Index`](specification.md#indirect-objects) and a checked
`visceral.resolver.Reference`. A sparse `std.Map<u64, visceral.resolver.Entry>`
works directly. The caller owns file layout, revisions and index integrity.

## Lookup contract

[Both functions](../src/loader.blood) return `Resolution<Loaded>` and can fail with
`LoadError`. Pass `visceral.resolver.LoadLimits {}` for defaults.

- `visceral.resolver.load(file, index, id, limits)` returns the requested object.
  A root reference remains a reference.
- `visceral.resolver.follow(file, index, id, limits)` follows root references to
  the terminal object. `Found.id` identifies that object. Both calls
  resolve a stream's indirect `/Length`. Other entries stay in the tree, including
  page parents, shared resources and repeated array references.
- `Null(.Absent)`, `Null(.Free)` and `Null(.Stale)` preserve the reason for an
  undefined reference. A defined null is `Found` with a `.Null` node.
  `Resolve(error)` carries index, identity, wrapper and length-body errors.
  `Object(error)` carries object syntax and capacity errors.

For an ordinary object (`value.packed` absent), `[start,end)` includes the header through `endobj`.
`[body_start,body_end)` covers the value through any `endstream`. Every
`value.nodes[i].source` is absolute in the same file. `value.nodes[0]` is
the root. A stream's root is its dictionary and stops just after `>>`.
Use the [preorder tree](specification.md#dictionaries-and-references) directly.

```blood
let contents = visceral.objects.lookup(value.nodes, value.bytes, 0, "Contents")
```

The result is an optional value index. The key has no slash. Direct null
counts as absent. Pass the object number and generation of a `.Reference`
through `visceral.resolver.reference(object, generation.to_i64())` for a
subsequent lookup. For `.Bytes(format, span)`, read the decoded bytes in
`value.bytes[span.start..span.end]`. No character encoding is assumed.
Use `visceral.objects.Full {}` with `objects.read` for the same name, literal
and hexadecimal readers on a standalone value.

## Compressed members

A page extraction caches validated object-stream tables for font and
graphics resources separately from those for named properties. Each
cache retains at most 16 tables, 32,768 nodes, 262,144 decoded name and string
bytes and 8,192 member records. Each table has at most 4,096 members.
The cache evicts the least recently used tables until all four totals
fit. More small tables can fit, so per-table metadata can grow. Each
table has at least one member. Larger streams still use the ordinary
loader limits without retention. The caches are private to one reader, page and set of limits.
Each hit checks the current row, owner wrapper, collection links, index and
member identity, and charges the original hop budget. No decoded payload
or borrowed slice escapes. Scratch starts from a capped estimate based
on the actual decoded stream size and grows under the existing limits.
[Regression tests](../tests/specification/packed_resolver_tests.blood)
check aliases, late siblings, slot mismatches and depleted budgets.

ISO 32000-1 §§7.5.6–8, Tables 16 and 18. Each type 2 row identifies a
generation-zero object by its object stream number and zero-based slot.
The [bridge](../src/compressed.blood) loads that stream through the same
current index as the requested object. It requires a physical, generation-zero
`/Type /ObjStm` with a complete wrapper. It decodes the exact encoded range
with [filters.decode](specification.md#filter-chains) and validates **all**
members with [object_streams.read](../src/object_streams.blood). The slot must
hold the requested number. A later free entry, replacement or changed owner
wins, even if the old stream still contains a plausible value.
The [revision check](document.md#reusing-object-numbers) also excludes
numbers taken from the free list. Custom indexes should preserve `Entry.reused`
for physical entries. The default is false when no reuse history is known.

On success `Found.id` identifies the member. The outer and body spans cover
the physical owner. `value.packed` supplies the owner's identity, slot and
encoded file range. Node sources are half-open offsets in the decoded owner.
Node links and name or string slices are local to the returned member.
`value.stream` is absent because a stream cannot itself be a member.

- A stale request gives `Null(.Stale)`. A missing, free or stale owner instead
  fails with `MissingOwner(reason)`. A compressed owner, wrong slot or invalid
  sibling fails with `ObjectStream(error)`. No search or fallback follows.
- `LoadLimits.hops` includes the owner and any indirect lengths on the same
  cycle-checked path. An ordinary stream's length may be compressed.
  The length of an object stream cannot be stored in any object stream.
  External data and, by default, extension graphs return `Resolve(.Unsupported)`.
  With `allow_object_collections`, the [collection check](../src/compressed.blood)
  follows generation-zero `/Extends` links to physical object stream wrappers.
  It charges every link and indirect length against the same hop budget.
  Two owners may share a length object. Each lookup counts, but a completed
  length chain leaves the active path before the next link.
  A null at the end of an `/Extends` chain has the same effect as omission.
  Optional `/F`, `/FFilter` and `/FDecodeParms` must likewise be absent
  or null. Physical aliases may end in explicit null or an absent, free or
  stale target (§7.3.10). The required owner must always exist.
  These lookups consume the same budget even when a value is shared.
  Cycles, reused numbers and compressed parents fail. It checks parent
  framing without decoding parent members. Only the indexed owner can
  supply a slot. The whole-document text profile enables this option.
  Unresolved filter parameters fail during decoding.
- Defaults allow 4,096 members, 16 MiB encoded, eight filters and 16 MiB
  output per stage. The node and decoded string budgets apply to the owner
  dictionary and separately to the combined member table. Each call prepares
  the table afresh. The caller bounds the number of lookups across calls.

### Packed greeting

The [582-byte file](../fixtures/synthetic/hello-packed.pdf) reuses the
redistributable greeting’s header, font and content. The new object stream,
xref, [test fragments](../tests/specification/packed_resolver_tests.blood),
[generated pages](../tests/fuzz/packed_tests.blood) and benchmark are original
synthetic examples redistributable with Visceral.

At `startxref` 437 the raw row for catalog `1 0 R` is `02 0006 0001`
at file bytes [509,514). Object 6 occupies [206,436). Its Flate data
[281,419) expands to 178 bytes beginning with `3 0 1 97 2 127 `.
Add 97 to `/First 15` for the catalog at decoded [112,141).
The page tree is slot 2 at [142,177) and page 3 is slot 0 at [15,111).
The [file reader](../tests/specification/packed_tests.blood) follows those
links to stream 5 and returns file bytes [144,188), ending in `Tj`, LF,
`ET`. The literal bytes are `48656c6c6f2c20426c6f6f6421`. Changing byte
513 to zero must fail with `ObjectStream(.Identity)` and return no page.

## Stream handoff

`value.stream` is absent on ordinary values. For `.Some(span)`, pass
**`file[span.start..span.end]`** to the filter layer. `span.length()` is
the resolved encoded length, including any EOL inside the declared data.
`span.next == body_end` follows the checked closing marker. Framing uses
[`visceral.streams.frame`](../src/streams.blood) without searching, copying
or decoding the payload. `streams.decode` accepts an already bounded slice
for the existing [single-filter subset](specification.md#bounded-streams).
Before decoding, check the dictionary for filters, parameters and external data
(`/F` means the in-file bytes are ignored). Encryption and external content
are outside this reader.

A missing, negative or non-integer length fails. `MissingLength(reason)`
distinguishes undefined targets. `InvalidLength` covers absent entries and
invalid values. Malformed or non-scalar indirect bodies can fail earlier in
the resolver. `Stream(error)` identifies bad framing. No error returns
a partial value or range.

## Limits and example

By default `window` covers the remaining file per indexed offset and includes
`endobj`. Reduce it to cap reads per object. Truncation can surface as
`Resolve(.Limit)`, syntax or framing failure. `nodes` defaults to 65,536
and `bytes` to 1,048,576 decoded name and string bytes per tree. Scratch
buffers start small and double on exhaustion up to those caps. The
[container limits](specification.md#dictionaries-and-references) also apply.
`hops` permits 64 lookups including the initial request, root aliases and
indirect lengths. Each call tracks its own active identities. Repeating a
number and generation on that path fails with `Cycle`. Exhaustion fails with
`HopLimit`. A caller walking a graph owns its cross-call traversal limits.

The [regression fragment](../tests/specification/loader_tests.blood) is
original, synthetic and redistributable. Backslashes below denote byte
escapes. Object 8 at offset 0 provides length 18 to object 7 at offset 18.

```text
8 2 obj 18 endobj\n7 0 obj <</L#65ngth 8 2 R/K[(A\\n)<4f5>/F#31]>>\nstream\r\n\x00endstream\nendobj!\nendstream\nendobj%
```

The dictionary occupies `[26,64)`. The decoded buffer is
`4c656e6774684b410a4f504631`. Both apparent closing words in `[73,91)`
are data. The body ends at 101 and the object at 108.
[The reference check](../tests/differential/reference.py) reads the length
object with pypdf, supplies it to the stream reader and checks the decoded
values, payload and remainder. [Generated tests](../tests/fuzz/loader_tests.blood)
vary the binary payload and reference chain independently.

The immutable reader retains a separate cache with the same aggregate
bounds from the page tree walk. Fonts, graphics states, XObjects and properties may
borrow those tables when node, name, member, filter and decoded byte
budgets match. Window, hop, encoded size and collection checks still run
on each access. See the [reader tests](../tests/specification/reader_tests.blood).
