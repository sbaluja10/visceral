# Page tree

ISO 32000-1:2008 §§7.7.2–3, Tables 28–30 define document order and inheritance.
Call [`visceral.pages.walk`](../src/page_tree.blood) with the catalog's indirect
`/Pages` reference, a mutable `Resolver` and `Limits`. The result is an ordered
vector of page descriptors. There is no byte cursor. On failure the caller
gets an error and no pages. Resolver side effects, such as cache fills, remain.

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
The global set checks only tree nodes. Each branch compares its nonnegative count to
the change in output length at exit. Empty branches require zero. Counts never determine
allocation size or skip work.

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
The [finite proof](../tests/verification/README.md#page-tree-refinement) covers a smaller domain.
