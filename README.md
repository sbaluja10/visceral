# PDF text coverage

[Tested commit `47bb89cda577`](https://github.com/sbaluja10/visceral/commit/47bb89cda577357bf5890a04fa051fbbfd9d0727) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52550194292) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**333 of 9,241 PDFs with text (3.60%)** matched both reference readers after removing only line breaks. This is 2.87% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`da539376de44`](https://github.com/sbaluja10/visceral/compare/da539376de446a4b9894799f861c1c53da14e5dd...47bb89cda577357bf5890a04fa051fbbfd9d0727).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 9,241 | +197 | 104,165 | +1,958 |
| Complete but blank | 635 | +20 | 1,353 | +25 |
| Failed | 1,721 | -217 | 10,754 | -1,983 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 333 | +2 | 1,179 | +22 |
| Agrees with both without whitespace | 3,139 | +46 | 44,084 | +497 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, built-in encodings for bare Symbol and ZapfDingbats, explicit encoding for ToUnicode gaps, Adobe glyph sequences, Adobe CID maps for GB1 and Japan1, path recovery for empty fills, device colours, line width and leading clips, Type1C-confirmed WinAnsi, pdfTeX TS1, PSTricks Type 3 bullet, linearized tables and streams, classic /T at row start, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, font path CMapName headers, CMap wrapper capacities through 256, legacy CMap wrappers, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**760 incomplete PDFs** still yielded 32,749 pages with text, including 22,727 after an earlier error. Of these PDFs, 251 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 901 | -24 | 5,205 | -21 |
| mapping | missing map | 85 | +6 | 333 | +25 |
| extract | cmap | 67 | +8 | 748 | +24 |
| open | malformed index | 60 | -193 | 282 | -2,398 |
| open | object load | 55 | -4 | 685 | -681 |
| open | document | 53 | -43 | 273 | -300 |
| mapping | outside codespace | 47 | +6 | 67 | +20 |
| extract | text runs | 45 | +2 | 198 | +4 |
| decode | flate | 43 | +39 | 861 | +857 |
| open | index limit | 40 | +39 | 681 | +578 |
| extract | cmap utf16 | 32 | +0 | 155 | +0 |
| extract | composite font | 31 | +0 | 104 | +4 |
| extract | font metadata | 31 | +0 | 31 | +0 |
| open | hybrid index | 26 | +2 | 39 | +12 |
| extract | font resolution | 24 | +20 | 171 | +17 |
| open | xref stream | 24 | +20 | 303 | +267 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | form | 22 | +2 | 61 | +14 |
| extract | simple codespace | 20 | -8 | 20 | -8 |
| extract | content syntax | 18 | +1 | 22 | +2 |
| extract | cmap range | 14 | +0 | 14 | +0 |
| extract | symbolic encoding | 11 | +0 | 15 | +0 |
| extract | differences | 10 | +0 | 19 | +0 |
| extract | font selection | 10 | -2 | 10 | -2 |
| extract | path scope | 9 | -56 | 26 | -287 |
| extract | unsupported operator | 9 | +0 | 67 | +1 |
| extract | actual text | 4 | +0 | 12 | +0 |
| extract | instruction | 3 | +0 | 12 | +0 |
| extract | cmap malformed | 2 | -9 | 22 | -82 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| extract | xobject | 1 | +0 | 3 | +0 |
| extract | font encoding | 0 | -23 | 0 | -29 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
