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
  the terminal object. `Found.id` and all spans describe that object. Both calls
  resolve a stream's indirect `/Length`. Other entries stay in the tree, including
  page parents, shared resources and repeated array references.
- `Null(.Absent)`, `Null(.Free)` and `Null(.Stale)` preserve the reason for an
  undefined reference. A defined null is `Found` with a `.Null` node.
  `Resolve(error)` carries index, identity, wrapper and length-body errors.
  `Object(error)` carries object syntax and capacity errors.

On `Found`, `[start,end)` includes the header through `endobj`.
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
