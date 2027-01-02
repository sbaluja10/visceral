# Page tree

ISO 32000-1:2008 §§7.7.2–3, Tables 28–30 define document order and inheritance.
Call [`visceral.pages.walk`](../src/page_tree.blood) with the catalog's indirect
`/Pages` reference, a mutable `Resolver` and `Limits`. The result is an ordered
vector of page descriptors. There is no byte cursor. On failure the caller
gets an error and no pages. Resolver side effects, such as cache fills, remain.

## From a catalog

Pass the trailer’s `/Root` identity and an object lookup for the same revision to the
[adapter](../src/page_objects.blood). For example, given a `visceral.resolver.Reference`
named `root` and a `visceral.pages.Lookup` named `source`, call

```blood
let adapter = visceral.pages.Adapter { source }
let pages = visceral.pages.from_catalog(root, mut adapter, .{})?
```

This returns the same `Vec<visceral.pages.Page>` as `walk`. Use `id.reference()` on
each stream to get the loader’s reference. For inline resources, reload the defining
`page.resources.owner` and look up its `Resources` entry. For indirect resources,
`Dictionary(id)` identifies the dictionary itself. No payload bytes enter the adapter.

Implement `Lookup.lookup(mut source, id)` with one bounded object read per call.
Return `Some(Object { id, nodes, bytes, stream })` with the **actual** resolved identity,
the successful [object parse](specification.md#dictionaries-and-references) trimmed to
`count` and `written`, and a Boolean indicating a validated stream. Node zero is the
root value or the stream dictionary. Move both vectors from the loader. Byte spans index
the decoded buffer. Absolute source positions do not affect traversal. Leave references
unresolved. Map absent, free and stale rows to `None` and propagate loader errors as
page errors, including `Unsupported` for unsupported locations. The provider owns byte,
node and decoding bounds within a call. A [synthetic index](../tests/integration/page_index.blood)
exercises this contract. The [file reader](file-reader.md) supplies the production lookup.

The catalog, its `/Pages` and every child reference must name the respective dictionary
directly. A child’s `Parent` back-link must match the immediate parent including its
generation. The walker already knows this identity. It sets `Budget.root` only for
the root, where an indirect `Parent` must be resolved under the same hop and lookup
limits. A null or undefined target is equivalent to an omitted key (§7.3.9).
Any actual parent at the root fails.
Decoded names determine the keys and types. The adapter resolves indirect values of
`Type`, `Kids`, `Count`, resources, both boxes and their coordinates, rotation, contents
and stream array elements. It retains terminal identities for `via`, resources and
streams. A missing or null dictionary value is absent, including an undefined optional
reference. Required values must exist. Null and non-stream array members fail.

Each adapter starts with a local allowance of 1,000,000 lookups, including catalog,
node and repeated stream requests. Each indirect value allows 32 hops by default.
`LookupLimit` and `HopLimit` stop before the next call. Neither budget relies on
`Count`. A repeated identity within a chain fails with `Repeat`. The entire chain is
discarded before the next value. A mismatched lookup fails with `WrongObject`.
As with `walk`, errors return no pages and spent lookups remain spent.

## Resolver contract

Implement `resolve` for a single document revision. The [example](../examples/page_tree.blood)
supplies already typed nodes. To connect a dictionary reader and an object resolver:

1. Look up the exact positive object number and generation. Supply the resolved identity
   in `Node.id`. A missing required target fails with `Missing`. Do not substitute a newer
   generation. The caller checks the xref, object ranges, generation availability and catalog.
2. Decode keys, apply PDF null semantics and resolve entry values. Require the actual
   `/Type`. Return `Pages` with the ordered indirect `Kids` references and integer `Count`,
   or `Page` with its own `Contents`. Pass the immediate `Parent` reference, if any.
   Ignore unrelated keys, including `Contents` on a branch. Return `Malformed` for
   missing required entries, wrong types, direct children, invalid rectangles or non-stream
   content targets. A wrong type must never become an absent inherited field.
3. Supply local attributes only. Keep direct resources accessible on the defining dictionary.
   Use `Dictionary(ref)` for indirect resources. Keep the original coordinate order and
   exact [numbers](specification.md#numeric-objects), plus `via` for an indirect box,
   rotation or contents array. A stream reference needs no payload.
4. Bound dictionary decoding, reference chains and temporary storage in the resolver.
   Check the supplied remaining `Budget` before building vectors. The walker checks sizes
   again on return. It cannot bound time or allocation inside a callback.

The walker does no file I/O, xref lookup, dictionary parsing, decoding, font lookup or
rendering. It assumes ordinary page trees. It does not validate the additional restrictions
on linearized documents or check the geometric relationships between page boxes.

## Descriptors and failures

Depth-first traversal follows `Kids` in array order. Every `Page` retains its identity
and parent. Each attribute has a defining `owner`. A nearer entry replaces the whole value,
including an empty inline resource dictionary or an explicit rotation of zero.
`Resources` and `MediaBox` must resolve for every leaf. When no `CropBox` exists, the final
media box supplies its value and owner. `degrees()` defaults to zero and preserves signed
multiples of 90 without normalization. The optional `rotate` distinguishes the default.
`Contents` is absent, one stream or a nonempty array. Reusing a stream is allowed and
each occurrence counts towards the budget.

The first error aborts the walk. Object number zero, a resolver identity mismatch,
a page at the root, any root parent, a missing or mismatched child parent, invalid rotation,
empty contents array and missing required inherited values all fail. A second encounter
with the same node identity fails with `Repeat`, including cycles and completed subtrees.
The identity check covers only tree nodes. Each branch compares its nonnegative count to
the change in output length at exit. Empty branches require zero. Counts never determine
allocation size or skip work.

For whole-document text, `allow_repeated_leaves` preserves each position
of a completed page in the same parent's Kids. Its parent and inherited
attributes are identical. The walker copies the validated descriptor after
charging the references again. Every occurrence counts toward the node,
stream and Count checks. Cycles, repeated branches and use under a different
parent still fail with `Repeat`.

Local defaults allow 128 levels including the root, 100,000 total nodes and 100,000
content references. Reserve one node for the root and charge every child when accepting
its parent's array. All size checks precede subtraction. An explicit stack stores each
open branch and its pending children. For N nodes and S stream references, expected work
with hashed identities and storage including output are O(N + S), excluding the resolver.

## Example and checks

The [synthetic dictionary fragments](../tests/specification/page_tree.txt), related typed
graphs and generated cases are original and redistributable with Visceral. The catalog
points to `8 0 R`. Its `/Kids[2 3 R 3 0 R]` visits branch `2 3 R` first.
Object 6 is physically first in the fragments. Object order has no effect.

| Page | Rotation | Resources owner | Media box owner | Crop box owner | Contents |
| --- | ---: | --- | --- | --- | --- |
| 6 4 R | −90 | 8 0 R | 8 0 R | 2 3 R | [9 1 R, 4 0 R] |
| 7 0 R | 0 | 7 0 R | 7 0 R | 2 3 R | absent |
| 3 0 R | 90 | 8 0 R | 8 0 R | 8 0 R | 4 0 R |

[Blood tests](../tests/specification/page_tree_tests.blood) check descriptors and strict
rejection. The [independent reference](../tests/differential/page_tree.py) pins the bytes,
adds streams and a file envelope in memory and checks pypdf's page order, attribute values,
resource references and contents. [Generated cases](../tests/fuzz/page_tree_tests.blood)
split arbitrary leaves, track order separately, walk parent links upwards and corrupt counts.
The [catalog tests](../tests/specification/page_objects_tests.blood) parse the same fragments,
check each body’s exclusive end and exercise indirect values and failures.
[Generated arrays](../tests/fuzz/page_objects_tests.blood) check ordering, generations and
the exact content budget. The [finite proof](../tests/verification/README.md#page-tree-refinement) covers a smaller domain.
