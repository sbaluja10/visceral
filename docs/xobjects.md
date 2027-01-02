# Named page XObjects

[ISO 32000-1:2008](specification.md) §§7.7.3, 7.8.3 and 8.8 bind a
`Do` operand to a name in the effective resource dictionary. Given a
[page descriptor](page-tree.md), the same file bytes and the current
[index](indexed-objects.md), pass the decoded name without its slash.

```blood
let x = visceral.xobjects.resolve(file, doc.index, page.resources, b"Tile", .{})?
let encoded = file[x.stream.start..x.stream.end]
```

The [resolver](../src/xobjects.blood) reopens the page or ancestor recorded by
the walker. It checks that the owner is a page or pages dictionary and that
`/Resources` matches the descriptor, including the terminal object number and
generation for an indirect dictionary. It follows an inline or indirect
`/XObject` dictionary and searches its direct keys by decoded bytes. A local
resource dictionary replaces the inherited one in full. There is no ancestor
search on a miss. Supply a descriptor from the same revision. This call does
not repeat the walk to verify ancestry.

[Page text extraction](page-text.md#executing-do) shares this lookup path
and executes forms with their own resources. Its image path needs only
stream identity, framing, subtype and dimensions. The descriptor API below
also reads pixel metadata and single filter declarations.

Within one page extraction the first successful page lookup can retain the
decoded names and unexpanded references from a fully reference-valued
dictionary. Every later lookup pays the original cost of reaching that
dictionary, including aliases and packed owners. A smaller budget takes the
ordinary path. Each target is still followed and checked independently.
Null or non-reference values leave the ordinary lookup path active so an
unused entry cannot fail an unrelated call. The table belongs to one
immutable page and its loader limits. A Form with its own resources bypasses
it. A Form with no resources uses the page table.

## Result and limits

`Descriptor.id` identifies the terminal stream, including through aliases.
`dictionary` spans its dictionary from `<<` through `>>`. The two stream offsets
bound the encoded payload and `stream.next` is just after `endstream`.
All ranges are absolute and half-open. There is no caller cursor. The
[indexed loader](../src/loader.blood) checks the wrapper, resolves `/Length`
and checks the marker at the declared end. No payload bytes are copied or
decoded. An absent filter or empty array gives `Filter.None` (§7.3.8.2, Table 5).
A single filter name may appear alone or in a singleton array. A chain of
names is unsupported. Non-name elements are malformed. The descriptor
makes no claim about parameters,
payload validity or decoder availability.

[Dictionary checks](../src/xobject_metadata.blood) require a name `/Subtype`
and accept `/Type` only as `/XObject` when present.

- **Image** (§8.9.5, Table 89) returns positive integer width and height,
  component depth (1, 2, 4, 8 or 16) and a device space or an ICCBased
  profile reference. Device spaces accept either the family name or a
  singleton array (§8.6.3). An image mask returns Stencil, defaults to one bit
  and excludes `/Mask` and `/ColorSpace`. Both entries respect indirect nulls
  and the shared lookup limit. Fax and JBIG2 require one bit,
  DCT and RunLength eight. Dimensions never size an allocation. Profile
  references, optional decoding parameters and pixel data remain unexamined.
- **Form** (§8.10, Table 95) requires a four-number bounding box. Preserve
  opposite corners in source order, exact real numbers and any indirect
  array identity. The optional six-number matrix defaults to the identity.
  `/FormType` defaults to 1 and must be 1. The optional resource dictionary
  is reported as inline or by its resolved reference. Its contents are
  never traversed.

`Missing` includes absent or null bindings and undefined, stale or free
targets. Required metadata with a null or wrong value is `Malformed`.
`WrongObject` reports a mismatch with the supplied resource descriptor.
`Unsupported` covers other subtypes, external streams (`/F`), reference
forms (`/Ref`), filter chains, JPX, unknown filters and other colour spaces.
Direct and indirect nulls count as absent, including for `/F` and `/Ref`.
Their lookup consumes the same budget as other metadata. A non-null file
specification is rejected without opening its target.
`Load` retains index, syntax, wrapper, framing, cycle and loader limit errors.
Failures return no partial data.

Default local limits are 127 decoded name bytes (`NameLimit`), 32 indexed
lookups per call (`LookupLimit`) and a 32 MiB window per indexed object.
NUL is invalid in a decoded name. The other [loader limits](indexed-objects.md#limits-and-example)
apply per path and per parsed tree. `resolver.follow_bounded` spends a shared
lookup allowance on the initial reference, each alias and each indirect
length even on failure. The caller controls the number of separate requests.

## Examples

The [three-page PDF](../fixtures/synthetic/xobjects.pdf) is original,
synthetic and redistributable. Every page uses the bytes `2f 54 69 6c 65 20 44 6f`
(`/Tile Do`). The inherited key `/T#69le` selects image 8 0 R, two gray
samples `41 42` at [570,572), next 582. Page 2 supplies its own indirect
resources and category, selecting form 9 0 R, box [-1 0 12 20] and bytes
`71 20 51` at [663,666), next 676. Page 3 inherits image 8 again.
[pypdf](../tests/differential/reference.py) checks the operators, bindings,
metadata and payloads. [Blood](../tests/specification/xobject_tests.blood)
also checks the exact spans, rejection cases and budgets.

For a real indexed example, run `.venv/bin/python tests/specification/iso_xobject.py`.
The [cross-check](../tests/specification/iso_xobject.py) uses the digest-pinned
standard outside Git. pypdf identifies `/Im0 Do` on PDF page 211 and checks
the two index entries. Blood uses those entries to inspect the clear
dictionaries and locate 4,112 opaque bytes at [8584190,8588302).
The result is a 163 × 124 DCT image with eight bits per component and
profile 1177 0 R. The standard has encrypted payloads. This example only
exercises dictionary lookup and raw framing with a supplied index.
