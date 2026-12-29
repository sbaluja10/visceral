# PDF text coverage

[Tested commit `b339b30d02b8`](https://github.com/sbaluja10/visceral/commit/b339b30d02b819e0968e46dea65afb7eb89172cc) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52525526484) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**324 of 7,906 PDFs with text (4.10%)** matched both reference readers after removing only line breaks. This is 2.79% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`78f9a75dfc86`](https://github.com/sbaluja10/visceral/compare/78f9a75dfc8672751990630d2ef093641e3f7cc4...b339b30d02b819e0968e46dea65afb7eb89172cc).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 7,906 | +325 | 94,880 | +2,278 |
| Complete but blank | 615 | +8 | 1,328 | +22 |
| Failed | 3,076 | -333 | 20,064 | -2,300 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 324 | +10 | 1,117 | +13 |
| Agrees with both without whitespace | 2,939 | +57 | 42,132 | +996 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, Type1C-confirmed WinAnsi, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, counted Flate line endings (LF, CRLF or CR). A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,159 incomplete PDFs** still yielded 39,857 pages with text, including 28,529 after an earlier error. Of these PDFs, 358 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,536 | +126 | 8,839 | +314 |
| mapping | missing map | 257 | +12 | 1,313 | +23 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| extract | font metadata | 137 | +8 | 713 | +28 |
| extract | cmap range | 124 | +13 | 128 | +13 |
| extract | cmap | 99 | +5 | 787 | +11 |
| open | document | 96 | +0 | 573 | +0 |
| extract | composite font | 81 | +0 | 876 | +3 |
| extract | path scope | 61 | -177 | 312 | -892 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | simple codespace | 51 | +3 | 211 | +3 |
| mapping | outside codespace | 39 | +3 | 45 | +6 |
| extract | text runs | 38 | +0 | 194 | +0 |
| extract | cmap malformed | 33 | +1 | 1,001 | +12 |
| extract | font selection | 32 | +2 | 32 | +2 |
| extract | cmap utf16 | 31 | +2 | 147 | +3 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | font encoding | 23 | +0 | 29 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | content syntax | 16 | +0 | 20 | +0 |
| extract | form | 15 | +2 | 37 | +9 |
| extract | symbolic encoding | 11 | +3 | 15 | +3 |
| extract | differences | 9 | +0 | 18 | +0 |
| extract | unsupported operator | 9 | -336 | 66 | -1,841 |
| extract | actual text | 4 | +0 | 11 | +0 |
| decode | flate | 4 | +0 | 4 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 3 | +0 | 12 | +0 |
| extract | font resolution | 2 | +0 | 154 | +3 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
