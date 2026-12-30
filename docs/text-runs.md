# From typed instructions to text runs

[Blood assembly](../src/runs.blood) connects the [content pipeline](specification.md#content-pipeline)
to [Unicode extraction](specification.md#unicode-extraction). Use one call for a whole page in a
single resource context. ISO 32000-1 §§8.4.2, 8.4.4, 9.3 and 9.4 define the font state and showing
operations. Simple fonts use single-byte codes under §9.6. For Type 0 fonts the Encoding
CMap defines the code boundaries (§9.7.6.2). Identity-H and Identity-V use pairs, high byte first (§9.7.5.2).
For pages containing `Do`, use [page text extraction](page-text.md#executing-do).
The standalone assembler lacks an XObject provider and rejects the call.

1. Keep the decoded source buffer and its complete, ordered `visceral.pipeline.Instruction` sequence.
   For multiple content streams, use one logical buffer with all offsets relative to it.
   Use `visceral.pipeline.decoded_with_profile(source, .Extended, mut scratch)` for both quotes
   and graphics state saves. The TextOnly result from `pipeline.decoded` also works.
2. Supply a sorted slice of `visceral.runs.Binding` for the page. Keys are decoded PDF name bytes
   without the slash, strictly increasing in unsigned lexicographic order. Empty names are legal.
   NUL, duplicate keys and names longer than the local 127-byte bound are rejected. Use the
   same opaque font IDs as the independent `FontMap` provider. Different pages may bind the same
   name to different IDs. Use `.Simple` for known simple fonts. For Type 0 fonts,
   `.IdentityH`, `.IdentityV`, `.RksjMs` and `.RksjPv` require the exact named Encoding
   [described here](page-text.md#adobe-cid-maps). Use `.FixedTwo` for a
   verified full two-byte Encoding stream with independent ToUnicode. Use `.Unsupported` for
   everything else. ToUnicode plays no part in
   selecting an encoding or finding code boundaries.
3. Call `visceral.runs.assemble(page, source, instructions, bindings, limits)`. Pass the returned
   `bytes` and `pieces` to `visceral.extraction.extract(bytes, pieces, provider, extraction_limits)`.
   Keep the source and pool with the records. Each page has its own pool and offset origin.

Each `BT` starts another object. Each `Tj`, `TJ`, `'` or `"` starts another run. Both counters
start at zero for the page, including empty objects and empty arrays. `Tf` selects a font inside
or outside a text object. Selection persists across `ET` and `BT`. `q` saves it and `Q` restores it,
including an absent selection. An unresolved [`gs`](specification.md#named-graphics-state) clears
the current binding. A show requires another `Tf` or a `Q` restoring a known font and encoding.
Quote spacing and positioning never produce characters or pieces.

Each decoded string starts a new sequence of one-byte or two-byte codes, even within `TJ`.
Each code points into the dense decoded pool, preserving leading zeros. All codes in a string share
its full source range, delimiters included. The pipeline retains no per-byte escape offsets.
Empty strings and exact numeric adjustments each have a separate piece and consume no pool bytes.
An empty `TJ` array contributes no pieces. Every range is half-open.

## Boundary and failure policy

The caller validates lexical spellings, decoded values and completeness of the instruction sequence.
The bridge checks nonempty, ordered source ranges, nested array ranges and decoded lengths against
available spelling space. It replays operand kinds and operator spans through the Extended instruction
validator, including its 32-frame stack and numeric constraints. It rejects mismatched operator tags.
It does not retokenize the stream, compare decoded values with source spellings, resolve dictionaries,
map glyphs or infer layout.

Choose `Limits` for available memory. The source byte cap and binding count cap are checked first,
then the binding table. These failures report index zero. Other errors report the zero-based
instruction index, or the instruction count for an incomplete final state. A missing binding
or unsupported encoding fails at `Tf`, even for an unused selection. For each string the entire
byte budget is checked first. An odd decoded length under either Identity encoding fails with
`OddCodeLength` at that show, even if another string follows. RKSJ outside its codespace
or missing a trailing byte fails with `InvalidCode`. The piece budget counts each
complete code, adjustment and empty string once. On any failure the whole result is discarded.
With ordered nonoverlapping spans, source length bounds the number of instructions and array elements.
Work is linear in the source bound and binding count plus one binary search per selection. Extra space
is proportional to the emitted bytes and pieces plus the bounded state stack.

## Example

The original, redistributable [simple-runs](../tests/specification/content.json) fragment ends at byte 58.

```text
BT /F#31 10 Tf [(A\041) -2.5 <> <00>] TJ /G 9 Tf (!) Tj ET
```

The [test provider](../tests/specification/run_tests.blood) binds F1 to 7 and G to 9.
Two runs in one object give pool `41 21 00 21` and six pieces. The first two share `[16,23)`.
The adjustment at `[24,28)` and empty string at `[29,31)` emit no text. The zero byte at
`[32,36)` maps to a space. The two occurrences of `21` map to `fi` and ★ respectively.
The result is `αfi ★`. [pypdf and Python](../tests/differential/reference.py) independently
check the operands and synthetic mappings. See also the [finite checks](../tests/verification/README.md#text-run-refinement).

## Identity-H example

The [identity-h-runs](../tests/specification/content.json) stream and example font map are
original synthetic test material, redistributable with Visceral. The caller resolves `f-1-1`
to Type 0 with `/Encoding /Identity-H` and supplies font ID 11.

```text
BT /f-1-1 9 Tf <0001> Tj [<00 73 0068> -25 <>] TJ (\000 ) ' 2 3 <8140> " ET
```

The final word ends at byte 75. Four shows give seven pieces in order. The codes are
`0001`, `0073`, `0068`, then after the adjustment and empty string, `0020` and `8140`.
The decoded pool is `00 01 00 73 00 68 00 20 81 40`. Both codes in the array point to
`[26,38)`. The [reference check](../tests/differential/reference.py) unpacks pypdf's
decoded strings individually as big-endian pairs.

The [synthetic ToUnicode map](../tests/specification/run_tests.blood) yields `ﬁsh 🌊`.
Code `0001` maps once to the ligature U+FB01. A marked-content consumer applying
`/ActualText <FEFF00660069>` to that glyph would emit `fi` once in its place (§14.9.4).
Run assembly and extraction leave this replacement decision to the caller.
