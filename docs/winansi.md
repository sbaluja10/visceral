# WinAnsi text in a simple font

[Bind one resolved font](../src/winansi.blood) before extracting its runs. Supply decoded PDF
names without the leading slash. This example assumes a nonsymbolic Type 1 font with explicit
`/Encoding /WinAnsiEncoding`, no `/Differences` and no `/ToUnicode`.

```blood
let font = visceral.winansi.bind(7, "Type1", "WinAnsiEncoding",
                                 .{ nonsymbolic: true, differences: false }, .None)?
let text = visceral.extraction.extract(bytes, pieces, font, limits)?
```

Use the [extraction contract](specification.md#unicode-extraction) for IDs, code spans, order and
budgets. A provider for multiple fonts can dispatch to each bound font by ID. The caller resolves
resources, validates font dictionaries, decodes strings and segments codes.

- Supply a parsed [ToUnicode CMap](specification.md#tounicode-cmaps) as `.Some(map)` when present.
  It takes priority for any font. Misses stay `Unmapped` or `OutsideCodespace`. Propagate errors
  from loading a declared map. Only a genuinely absent map permits the WinAnsi path.
- Without a map, binding accepts only `Type1` and `TrueType`, confirmed nonsymbolic, with
  explicit `WinAnsiEncoding` as the encoding name or dictionary `BaseEncoding`. Reject even
  an empty `Differences` array. Failures distinguish `Subtype`, `Symbolic` (including unconfirmed
  status), `Differences` and `Encoding` in that order. No inference from font names or byte values.
- A different ID returns `MissingMap`. For WinAnsi each code is exactly one byte. Other widths
  return `OutsideCodespace`. Undefined bytes return `Unmapped` and emit nothing. Lookup takes
  constant work and returns at most one scalar. A supplied CMap keeps its own bounds.

The page reader handles [Type 1 Differences](page-text.md#type-1-differences)
separately. The standalone WinAnsi binding above still rejects them.

## From glyph names to text

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf)
§§9.6.6 and 9.10.2 lead from the WIN column of Annex D.2 to a glyph name and its Adobe Glyph
List value. For a known WinAnsi byte, `character(code)` exposes that scalar as `glyph` and
the extracted scalar as `text`. Neither is a font program glyph index. The two values agree
except for the duplicate codes in notes 5 and 6, where extraction preserves the stated meaning.

| Hex codes | Glyph and text |
| --- | --- |
| 00–1F | Undefined |
| 20–7E | Printable ASCII including ordinary space and hyphen |
| 7F, 81, 8D, 8F, 90, 9D | Spare codes for `bullet` U+2022 under note 3. The primary bullet is 95. |
| Other 80–9F | Euro, quotes, dashes, letters and other assigned Windows-1252 characters |
| A0, AD | `space` U+0020 and `hyphen` U+002D, with text U+00A0 and U+00AD respectively |
| Other A1–FF | Latin-1 values, including `mu` U+00B5 |

The implementation encodes these numeric relationships directly. No font, standard pages or
third-party mapping tables are redistributed. The [independent check](../tests/specification/winansi.py)
uses the [digest-pinned standard](../tests/specification/iso_tables.py) locally. It reads 216 unique
octal WIN assignments on printed pages 653–656, applies the notes, and looks up names with the
Adobe Glyph List in pinned pypdf 6.21.4. It checks all 256 pairs against Python CP1252 with the
reviewed PDF exceptions. The Blood job compares the native export to the same pairs. Run
`make iso-tables PYTHON=.venv/bin/python` for both checks. The pypdf WinAnsi decoder itself
returns the numeric controls for 00–1F and the six spare codes. The check pins those 38 differences.

## Price example

The original, redistributable [winansi-price fragment](../tests/specification/content.json)
sets /F1 as above. The [test](../tests/specification/winansi_tests.blood) reads
`<93436166E994207F2035A080>` at offset 13, stops at 39 and extracts **“Café” • 5 €**.
The twelve records each point to two source digits. With a budget of eleven scalars,
extraction fails at piece 11 without partial output. The [reference runner](../tests/differential/reference.py)
checks the operators, bytes and text independently.
