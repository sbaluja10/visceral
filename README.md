# PDF text coverage

[Tested commit `da539376de44`](https://github.com/sbaluja10/visceral/commit/da539376de446a4b9894799f861c1c53da14e5dd) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52544453863) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**331 of 9,044 PDFs with text (3.66%)** matched both reference readers after removing only line breaks. This is 2.85% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`960947a34e5c`](https://github.com/sbaluja10/visceral/compare/960947a34e5c263536e66c3140c72db1233d789c...da539376de446a4b9894799f861c1c53da14e5dd).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 9,044 | +438 | 102,207 | +4,778 |
| Complete but blank | 615 | +0 | 1,328 | +0 |
| Failed | 1,938 | -438 | 12,737 | -4,778 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 331 | +0 | 1,157 | +32 |
| Agrees with both without whitespace | 3,093 | +56 | 43,587 | +1,193 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, built-in encodings for bare Symbol and ZapfDingbats, explicit encoding for ToUnicode gaps, Adobe glyph sequences, Adobe CID maps for GB1 and Japan1, Type1C-confirmed WinAnsi, PSTricks Type 3 bullet, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, font path CMapName headers, CMap wrapper capacities through 256, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**805 incomplete PDFs** still yielded 33,903 pages with text, including 23,742 after an earlier error. Of these PDFs, 283 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 925 | -223 | 5,226 | -2,246 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| open | document | 96 | +0 | 573 | +0 |
| mapping | missing map | 79 | -113 | 308 | -804 |
| extract | path scope | 65 | +3 | 313 | +0 |
| extract | cmap | 59 | -40 | 724 | -64 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | text runs | 43 | +3 | 194 | +0 |
| mapping | outside codespace | 41 | +0 | 47 | +0 |
| extract | cmap utf16 | 32 | +1 | 155 | +8 |
| extract | composite font | 31 | -50 | 100 | -776 |
| extract | font metadata | 31 | +0 | 31 | +0 |
| extract | simple codespace | 28 | +0 | 28 | +0 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | font encoding | 23 | +0 | 29 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | form | 20 | +2 | 47 | +1 |
| extract | content syntax | 17 | +0 | 20 | +0 |
| extract | cmap range | 14 | +0 | 14 | +0 |
| extract | font selection | 12 | +0 | 12 | +0 |
| extract | cmap malformed | 11 | -22 | 104 | -897 |
| extract | symbolic encoding | 11 | +0 | 15 | +0 |
| extract | differences | 10 | +0 | 19 | +0 |
| extract | unsupported operator | 9 | +0 | 66 | +0 |
| extract | actual text | 4 | +0 | 12 | +0 |
| decode | flate | 4 | +0 | 4 | +0 |
| extract | font resolution | 4 | +0 | 154 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 3 | +0 | 12 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | xobject | 1 | +1 | 3 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
