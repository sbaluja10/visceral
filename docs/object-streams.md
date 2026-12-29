# Object stream members

ISO 32000-1 §§7.5.7 and 7.5.8.3, Tables 16 and 18. The [synthetic PDF](../fixtures/synthetic/hello-objects.pdf)
reuses the first 441 bytes of Visceral’s one-page greeting. It adds a Flate
object stream at file byte 441 and a cross-reference stream at 587. These
examples were written for Visceral and may be redistributed with it.

Stream 6 has 55 encoded bytes. Its dictionary and 48 decoded bytes are

    <</Type/ObjStm/N 2/First 8/Length 55/Filter/FlateDecode>>
    8 0 7 8 (Blood) <</Title(A\053B)/Subject 8 0 R>>

The final line ends at the second `>`. The header occupies bytes [0,8).
Row 7 is `02 0006 0001`. For request 7 0, select pair 1, add its offset
8 to 8 and read the information dictionary at [16,48). Its title decodes
to `41 2b 42`. Its subject is a reference at [41,46). A separate request
for 8 0 uses row `02 0006 0000` and returns the literal at [8,15) with
bytes `42 6c 6f 6f 64`. Byte 15 is a separator. Discard all output on error.

## Prepare once

Call [`visceral.object_streams.read(dict, names, root, owner, data, limit, mut nodes, mut bytes)`](../src/object_streams.blood).
Supply the successful object parse of the stream dictionary, its decoded bytes
and root node index, the stream's verified `resolver.Reference`, exactly the
decoded payload and a member limit. The caller bounds decompression. Supply
space for the **combined** nodes and decoded name/string bytes of every member.

The reader requires a direct name `/Type /ObjStm`, a positive direct integer
`/N` and a direct integer `/First` within the payload. This implementation
requires a nonempty stream and an exact first token at /First. A later
offset may include leading PDF whitespace or complete comments (§§7.2.2–3).
Preserve the declared offset and exclude this trivia from the source span.
A comment cannot straddle an offset. A delimiter can start
the first value immediately after the final offset.

- Read exactly N integer pairs before First. Numbers must fit the signed
  integer reader. Object numbers are positive, distinct and different from
  the stream number. They need not increase. Offsets start at zero and
  strictly increase. Check each against the remaining bytes before addition.
- Parse each value once with `objects.read` and `objects.Full`, clipping
  lookahead at the following offset. Reject split tokens, extra objects,
  stream bodies, `obj` and `endobj` wrappers and a reference as the entire value.
  Checking every span prevents a later lookup inside a string or comment.
  A malformed unrequested member rejects the whole stream.
- Both owner and member have generation zero. Reject an indirect `/Length`
  pointing to a member of this stream. A present `/Extends` must refer to
  a distinct generation-zero object outside the member set.
- The member limit and buffer lengths are local policy. Temporary pairs and
  a set of object numbers take O(N) additional space. The table retains one
  record per member. Discard the buffers on failure, including nested
  `Object` errors for malformed values, depth and capacity limits.

## Select a member

`table.first`, `table.count()` and `table.pair(i)` expose the decoded base,
member count and optional object number and relative offset at index i.
Pass a requested identity and the **current** [cross-reference row](xref-streams.md)
to `table.lookup(id, row)`. This constant-time lookup checks the type 2
location, owner, zero-based index and requested identity against the row
and pair. Keep the table and both output buffers together.

```blood
let member = table.lookup(id, row)?
let tree = nodes[member.nodes.start..member.nodes.end]
let text = bytes[member.bytes.start..member.bytes.end]
let subject = visceral.objects.lookup(tree, text, 0, "Subject")
```

`member.value` is the root value. Node links index `tree` and byte values
index `text`. All node and member source ranges are half-open offsets in
the **decoded stream**, excluding leading and trailing trivia. Nested references remain
unresolved. The [Blood example](../tests/specification/object_stream_tests.blood)
and [strict pypdf check](../tests/differential/reference.py) exercise both members.

The caller handles xref discovery and merging, file identity, stream framing,
filters and encryption. It must check document-wide exclusions such as the
encryption dictionary, lengths of other object streams and linearized-file
restrictions, free-list history, and the types and acyclicity of extension
links. The [indexed loader](indexed-objects.md#compressed-members) resolves current
type 2 entries and rejects extension graphs.

## Offset before a separator

Change byte 6 of the decoded greeting above from 8 to 7. In
`8 0 7 7 (Blood) <</Title(A\053B)/Subject 8 0 R>>`, the second
member's declared interval is [15,48). At byte 15 the space separates
the values (§7.2.2). Read the dictionary at [16,48), preserving offset 7
and title bytes `41 2b 42`. The exclusive cursor is 48. An empty interval,
split token or comment, or extra value rejects the whole table.
