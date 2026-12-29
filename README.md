# PDF text coverage

[Tested commit `78f9a75dfc86`](https://github.com/sbaluja10/visceral/commit/78f9a75dfc8672751990630d2ef093641e3f7cc4) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52522531473) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**314 of 7,581 PDFs with text (4.14%)** matched both reference readers after removing only line breaks. This is 2.71% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`89972ea46022`](https://github.com/sbaluja10/visceral/compare/89972ea46022a78d400d5b7e206b30fdc465fbe3...78f9a75dfc8672751990630d2ef093641e3f7cc4).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 7,581 | +578 | 92,602 | +1,904 |
| Complete but blank | 607 | +1 | 1,306 | +1 |
| Failed | 3,409 | -579 | 22,364 | -1,905 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 314 | +36 | 1,104 | +46 |
| Agrees with both without whitespace | 2,882 | +164 | 41,136 | +372 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, Type1C-confirmed WinAnsi, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,276 incomplete PDFs** still yielded 41,132 pages with text, including 30,341 after an earlier error. Of these PDFs, 371 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,410 | +76 | 8,525 | +1,104 |
| extract | unsupported operator | 345 | +15 | 1,907 | +51 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| mapping | missing map | 245 | -122 | 1,290 | -201 |
| extract | path scope | 238 | +3 | 1,204 | +0 |
| extract | font metadata | 129 | -197 | 685 | -1,740 |
| extract | cmap range | 111 | +0 | 115 | +0 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap | 94 | -46 | 776 | -44 |
| extract | composite font | 81 | +1 | 873 | +1 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | simple codespace | 48 | +1 | 208 | +1 |
| extract | text runs | 38 | +2 | 194 | +0 |
| mapping | outside codespace | 36 | +0 | 39 | +0 |
| extract | cmap malformed | 32 | -42 | 989 | -25 |
| extract | font selection | 30 | -2 | 30 | -2 |
| extract | cmap utf16 | 29 | -98 | 144 | -95 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | font encoding | 23 | +1 | 29 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | content syntax | 16 | +0 | 20 | +0 |
| extract | form | 13 | +0 | 28 | +0 |
| extract | differences | 9 | -1 | 18 | -6 |
| extract | symbolic encoding | 8 | -171 | 12 | -949 |
| extract | actual text | 4 | +0 | 11 | +0 |
| decode | flate | 4 | +0 | 4 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 3 | +1 | 12 | +0 |
| extract | font resolution | 2 | +0 | 151 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
