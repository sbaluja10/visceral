# Page fonts and embedded ToUnicode maps

ISO 32000-1 §§7.7.3, 7.8.3 and 9.3.1 give a `Tf` name meaning in a resource
dictionary. In [the synthetic PDF](../fixtures/synthetic/mapped.pdf),
`BT /F#31 12 Tf <21> Tj ET` selects `F1` and shows byte `21`. The page inherits
an inline dictionary from `2 0 R`. Its `/Font 6 0 R` entry leads to font
`4 0 R` and `/ToUnicode 7 0 R`. Blood inflates the 223 bytes at [555,778)
and reads all 331 decoded bytes. The destination `00660069` gives two Unicode
scalars, `fi`, under §§9.10.2–3. The content stream occupies [355,380) in the
file. The spelling `<21>` occupies [15,19) within the decoded content.

## Using the provider

Create one [table](../src/page_fonts.blood) per immutable document revision.
Pass that revision's file bytes, [index](indexed-objects.md), the
[page descriptor](page-tree.md#from-a-catalog)'s resources and the decoded
name bytes from the `Tf` instruction, without a slash. Names can contain
non-UTF-8 bytes. Keep the selected ID with the text state.

```blood
let fonts = visceral.fonts.Fonts.new(.{})
let font = visceral.fonts.resolve(file, index, page.resources, name, mut fonts)?
let pieces: Vec<visceral.extraction.Piece> = [
    .{ page: page.id.number, object: 0, run: 0, font, source: .{ start: 15, end: 19 },
       item: .Code(.{ start: 0, end: 1 }) },
]
let text = visceral.extraction.extract(b"!", pieces, fonts, .{ pieces: 1, scalars: 2 })?
```

Reuse the table across pages and keep the same file and index throughout.
Each `resolve` call starts a new resource lookup. [Page text](page-text.md)
shares the parsed font category within each page or form frame. Returning
from a form restores the caller's category and selected font.
For inline resources the provider loads the defining owner. For an indirect
resource dictionary it starts at the resolved dictionary itself. It looks up
only the selected name in that context. Both `/Font` and its entries may
be direct or indirect. Aliases of a font share one ID. `fonts.info(id)`
returns the terminal object number and generation containing the font,
the dictionary's opening offset, whether it is composite and the
optional terminal ToUnicode stream reference. The offset distinguishes
several direct fonts in one object. It addresses the original file for a
physical owner and the decoded object stream for a [compressed owner](indexed-objects.md#compressed-members).
IDs are one-based and local to the table.

Supply the exact bytes of each complete character code to
[extraction](specification.md#unicode-extraction). A missing or null
`/ToUnicode` yields `MissingMap`, as does an unknown provider ID. An existing
map distinguishes `Unmapped` from `OutsideCodespace`. All three emit no text.
This provider implements the embedded map step only. The caller still owns
code boundaries, text and graphics state, run order and layout. No encoding,
glyph or whitespace fallback is applied.

## Bounds and errors

Each selection makes at most six [follow calls](indexed-objects.md), one each
for the initial object, font category, font, type, subtype and map. Each has
its own alias and length budget (64 lookups by default), 8 MiB read window per
indexed object, 65,536 nodes and 1 MiB of name and string bytes per tree.
A repeated dictionary on the selection path or a cycle within a chain fails.
The caller bounds the number of selections and work inside its index.

The default `visceral.fonts.Limits` permits 1,024 distinct fonts, 4 MiB per
encoded map, eight [filters](specification.md#filter-chains), 4 MiB per
intermediate or decoded result and 16 MiB of decoded source across retained
maps. Page extraction also charges decoded [Type 1 font programs](page-text.md#embedded-type-1-programs)
to this total. The remaining total limits output before inflation. The
[CMap reader](specification.md#tounicode-cmaps) imposes its own additional caps.
The table retains parsed maps. Rebinding the same font rechecks the dictionary
path and reuses its map. Different font dictionaries count separately even
when they reference the same stream.

Both page extraction calls pass the [Flate separator policy](file-reader.md#counted-flate-line-endings)
to the font table. For standalone lookups use `Fonts.new(limits, .CountedEol)`.
The optional third argument `allow_flate_lf_before_eol` only affects ToUnicode
maps in `.CountedEol` mode. The default is strict. A counted separator consumes
the map's encoded budget.
It never enters the decoded CMap or the page's content ranges. For Type 1 FontFile,
either non-strict mode accepts a counted LF or CRLF. Type1C and Type 3
glyph programs retain strict framing.

The [mapped example](../tests/specification/flate_eol_tests.blood) changes
object 7's length from 223 to 224 and its final separator to CR. Python zlib
consumes bytes `[555,778)` and leaves the CR at 778 before `endstream`.
Only `.CountedEol` accepts that CR. The map still decodes to 331 bytes, and
code `21` at decoded page range `[15,19)` still gives `fi`, as in
[the pypdf check](../tests/differential/reference.py).

The table rejects [empty mapping blocks](specification.md#empty-mapping-blocks) by default.
To accept them, set `allow_empty_cmap_blocks: true` in `visceral.fonts.Limits`. For both
`visceral.page_text.extract` and `visceral.page_text.extract_tagged`, pass
`visceral.page_text.Limits { fonts: .{ allow_empty_cmap_blocks: true } }`.
This option is independent of [wide codespace repair](#wide-simple-font-codespace).
All font, width, UTF-16 and byte limits still apply. The option leaves Type 1 fallback rules
unchanged. Check `page.extraction` for success. A page can retain decoded bytes after a font
error without returning any extracted text.

The same limits expose further independent, default-off ToUnicode options.
[`allow_bmp_identity_holes`](specification.md#complete-bmp-identity-maps) applies only
to composite fonts. Surrogate codes have outcome `Unmapped`. Callers requiring complete
text must check every record. [`allow_legacy_cid_info`](specification.md#legacy-cidsysteminfo-headers)
accepts two leading dictionary spellings in the decoded CMap stream.
[`allow_font_path_cmap_name`](specification.md#font-paths-in-cmapname) recognises a
wrapped resource name containing an absolute font path.
[`allow_legacy_cmap_wrapper`](specification.md#legacy-cmap-wrappers) recognises
specific Adobe/UCS resource names, the split registration operator and
the spelling `currendict` in an otherwise standard paired trailer.
It also accepts one paired CAD spelling with escaped parenthesized
Adobe/UCS fields, quoted `(def)` and `(2)` literals, and one final `end`.
The single final `end` and the quoted values must occur together.
For a wrapped map it also accepts a bounded name with spaces when it
reproduces the declared registry, ordering and zero supplement. A version 1
type-zero header must explicitly specify horizontal writing. The normal
ToUnicode block parser still requires valid bf mappings and rejects CID
operators, overlapping assignments and invalid UTF-16.
[`allow_large_cmap_dict`](specification.md#cmap-wrapper-capacity) accepts an outer
wrapper dictionary capacity up to 256. These options preserve font selection,
fallback and all mapping counts.

The provider requires `/Type /Font` and a Type0, Type1, MMType1, TrueType or
Type3 subtype. It checks one-byte codespaces for simple fonts. It does not
validate glyph programs, metrics, descendant fonts or compatibility with a
composite encoding. Use an unencrypted file. External streams and `/UseCMap`
are unsupported. Indirect `/F` and `/UseCMap` entries are rejected without
following their targets, even if a target is null. Indirect filter declarations
fail as unresolved. A missing or null name entry or font category gives
`MissingFont`, including when the null value is indirect. As a strict diagnostic,
an explicit dangling, free or stale reference on this path gives `Undefined`,
including for a supplied map reference. Wrong types, malformed streams,
unsupported forms and exhausted limits return errors without publishing a
font or charging decoded bytes. No file cursor changes.

## Wide simple-font codespace

ISO 32000-1 §§9.6 and 9.10.3 require one-byte character codes and codespaces for
simple fonts. For a one-byte mapping in a two-byte codespace, the standalone
reader reports `Range`. The provider reports `CMap(.Range)` by default.

To enable compatibility for wide declarations, set the option on the provider
or on either page text entry point.

```blood
let fonts = visceral.fonts.Fonts.new(.{ allow_wide_simple_codespace: true })
let page = visceral.page_text.extract_tagged(reader, 0, .{
    fonts: .{ allow_wide_simple_codespace: true },
})?
```

After checking the font subtype, the provider may interpret a sole
`<0000> <FFFF>` declaration as `<00> <FF>` for a simple font. It accepts
one-byte sources, including both endpoints of every `bfrange`. For Type 1,
MMType1 and TrueType fonts it also recognises two zero-padding conventions.

- A sequence of one-byte `bfchar` mappings ends with exactly one
  `<0020> <0020>` pair. The final pair maps byte `20` to U+0020. Any other
  declaration for `20`, even an identical one, rejects the entire map.
- Every mapping is a sequential `bfrange` with two-byte endpoints in
  `0000`–`00FF`. Removing the common zero prefix preserves all intervals,
  gaps, destination increments and declaration spans. Arrays and mixed
  block kinds are ineligible for this conversion.

These are local compatibility rules. ISO 32000-1 §§9.4.3 and 9.10.3 still
require each shown byte to select a separate code in a one-byte codespace.
No shown string changes. The provider sets `Info.repaired_codespace` only
when it narrowed the codespace. The decoded byte budget covers the original
stream. Type 0 fonts, the standalone reader and valid maps are unchanged.
For the sole full-width declaration the effective codespace includes all
256 single bytes. A missing entry is `Unmapped` before optional gap recovery.
A two-byte query remains `OutsideCodespace`.

The same option allows split declarations for Type 1, MMType1 and TrueType.
One form contains exactly `<00> <EF>` followed by `<F000> <FFFF>`. After validating
the entire map, the provider checks the highest source endpoint. Width sorts
first and ranges cannot overlap, so an endpoint at or below `EF` proves every
mapping uses one byte. Only then can the provider discard the second range.
No entry or span changes in that case.

A second case covers a wrapped split table with only `bfchar` entries.
A final `EF` → U+00EF followed by consecutive sources `F000` through at most
`F00F` can extend the single-byte range. Each destination must independently
match U+00F0 plus the source offset. For example, `F001` → U+00F1 maps
byte F1 and retains its original declaration span.

The [numeric split](../tests/specification/frontier_fonts_tests.blood)
declares `<00> <FF>` followed by `<0100> <FFFF>` in one wrapped codespace
block. Strict selection rejects the overlapping prefixes. Recovery keeps
the byte range only when every mapping block contains 1–100 `bfchar`
entries and every source is a single byte. A padded final space, ranges,
an additional codespace or a mixed-width key disqualifies this form.

For both wrapped repairs, an initial byte-zero pair U+FFFD then U+FFFF
leaves zero unmapped if there is at least one more byte mapping. Only
the numeric split also allows a leading U+FFFD placeholder for byte zero
followed immediately by a single U+0020–U+FFFC scalar for the same byte.
The second declaration and its source span survive. A lone U+FFFD is
preserved. A third zero entry still fails the overlap check.
Other split declarations, overlaps, bad destinations and invalid counts
remain subject to the original checks.

The original, redistributable `tounicode-unused-codespace` example consumes
165 bytes including the final LF. The standalone reader retains both ranges.
Strict simple-font selection reports `SimpleCodespace`. With recovery, the
string at [11,23) in `BT /F 9 Tf <41eeeff0ff> Tj ET` yields fi from [88,103)
and αβ from [129,145). pypdf 6.21.4 agrees on all three mappings. The final
two bytes, like every single byte from `F0` to `FF`, are `OutsideCodespace`
even with [gap recovery](specification.md#simple-font-tounicode-gaps).

The original, redistributable `wide-simple-codespace` fragment in
[content.json](../tests/specification/content.json) declares the full two-byte
range for one-byte sources. With recovery the reader consumes all 155 decoded
bytes including the last LF. In `BT /F 9 Tf <208081ff> Tj ET`, the string
occupies [11,21). Byte `20` maps to fi from [78,93), bytes `80` and `81` map
to α and β from [119,135), and `FF` has no mapping. pypdf 6.21.4 agrees on
all three source keys and destinations.

Two more original, redistributable examples in the same file check the
padding rules against pypdf 6.21.4. In `tounicode-padded-space` the reader
consumes 126 bytes including the last LF. Code `41` selects fi at [78,93)
and `20` selects space at [94,107). In `tounicode-padded-ranges` it consumes
144 bytes. Codes `41` and `42` select α and β at [79,99), and `FF` selects
U+1F680 at [100,124). Strict selection reports `CMap(.Range)` and
`SimpleCodespace` respectively. Both maps retain gaps as `Unmapped`.

## Evidence

The PDF, [incremental objects](../tests/specification/font_pages.txt), lesson,
benchmark and test fragments are original synthetic examples redistributable
with Visceral. [Blood](../tests/specification/page_fonts_tests.blood) and
[pypdf](../tests/differential/reference.py) also check a two-page update.
Both pages share object 5. The second page overrides the resources with
`9 0 R`, so the same code under `/F1` yields λ. The combined text is `fiλ`.
[Generated cases](../tests/fuzz/page_fonts_tests.blood) vary names,
generations, destinations and budgets. The [finite proof](../tests/verification/README.md#page-font-refinement)
checks a smaller pair of contexts.

For opt-in horizontal two-byte Encoding streams, `cidchar` and `cidrange`
assignments may appear in any order. A single 8 KiB bitmap tracks all
65,536 possible source codes across blocks. Overlaps fail even if their
CID values agree. [Encoding tests](../tests/specification/encoding_stream_tests.blood)
check both endpoints and preserve the original bytes for ToUnicode.
