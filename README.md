# PDF text coverage

[Tested commit `960947a34e5c`](https://github.com/sbaluja10/visceral/commit/960947a34e5c263536e66c3140c72db1233d789c) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52534988517) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**331 of 8,606 PDFs with text (3.85%)** matched both reference readers after removing only line breaks. This is 2.85% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`b339b30d02b8`](https://github.com/sbaluja10/visceral/compare/b339b30d02b819e0968e46dea65afb7eb89172cc...960947a34e5c263536e66c3140c72db1233d789c).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 8,606 | +700 | 97,429 | +2,549 |
| Complete but blank | 615 | +0 | 1,328 | +0 |
| Failed | 2,376 | -700 | 17,515 | -2,549 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 331 | +7 | 1,125 | +8 |
| Agrees with both without whitespace | 3,037 | +98 | 42,394 | +262 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, explicit encoding for ToUnicode gaps, Type1C-confirmed WinAnsi, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**973 incomplete PDFs** still yielded 35,298 pages with text, including 24,822 after an earlier error. Of these PDFs, 312 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,148 | -388 | 7,472 | -1,367 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| mapping | missing map | 192 | -65 | 1,112 | -201 |
| extract | cmap | 99 | +0 | 788 | +1 |
| open | document | 96 | +0 | 573 | +0 |
| extract | composite font | 81 | +0 | 876 | +0 |
| extract | path scope | 62 | +1 | 313 | +1 |
| open | object load | 59 | +0 | 1,366 | +0 |
| mapping | outside codespace | 41 | +2 | 47 | +2 |
| extract | text runs | 40 | +2 | 194 | +0 |
| extract | cmap malformed | 33 | +0 | 1,001 | +0 |
| extract | cmap utf16 | 31 | +0 | 147 | +0 |
| extract | font metadata | 31 | -106 | 31 | -682 |
| extract | simple codespace | 28 | -23 | 28 | -183 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | font encoding | 23 | +0 | 29 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | form | 18 | +3 | 46 | +9 |
| extract | content syntax | 17 | +1 | 20 | +0 |
| extract | cmap range | 14 | -110 | 14 | -114 |
| extract | font selection | 12 | -20 | 12 | -20 |
| extract | symbolic encoding | 11 | +0 | 15 | +0 |
| extract | differences | 10 | +1 | 19 | +1 |
| extract | unsupported operator | 9 | +0 | 66 | +0 |
| extract | actual text | 4 | +0 | 12 | +1 |
| decode | flate | 4 | +0 | 4 | +0 |
| extract | font resolution | 4 | +2 | 154 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 3 | +0 | 12 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | xobject | 0 | +0 | 3 | +3 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
