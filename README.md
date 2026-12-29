# PDF text coverage

[Tested commit `77a2dc01d8cc`](https://github.com/sbaluja10/visceral/commit/77a2dc01d8cc9bf31fceb53e8b34b36d3920c3bb) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52514365019) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**263 of 5,577 PDFs with text (4.72%)** matched both reference readers after removing only line breaks. This is 2.27% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`613621b7b367`](https://github.com/sbaluja10/visceral/compare/613621b7b36774eaf18d21bec8e6354afd86f680...77a2dc01d8cc9bf31fceb53e8b34b36d3920c3bb).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 5,577 | +362 | 82,601 | +3,700 |
| Complete but blank | 605 | +2 | 1,304 | +3 |
| Failed | 5,415 | -364 | 32,367 | -3,703 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 263 | +4 | 1,032 | +8 |
| Agrees with both without whitespace | 2,308 | +65 | 39,076 | +833 |

The tagged reader uses compact cross-reference support, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,633 incomplete PDFs** still yielded 46,774 pages with text, including 33,681 after an earlier error. Of these PDFs, 490 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | missing map | 1,264 | +406 | 9,695 | +2,037 |
| mapping | unmapped | 1,236 | +165 | 6,551 | +682 |
| extract | font selection | 524 | +14 | 605 | +14 |
| extract | unsupported operator | 316 | +114 | 1,848 | +147 |
| extract | font metadata | 299 | -348 | 2,424 | -3,201 |
| extract | font resolution | 263 | +13 | 429 | +13 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| extract | path scope | 228 | +7 | 1,204 | +13 |
| extract | symbolic encoding | 170 | +41 | 955 | +395 |
| extract | cmap utf16 | 125 | +6 | 239 | +6 |
| extract | cmap | 108 | +5 | 788 | +8 |
| extract | cmap range | 104 | +23 | 108 | +23 |
| open | document | 96 | +0 | 573 | +0 |
| extract | composite font | 77 | +8 | 869 | +8 |
| extract | cmap malformed | 74 | +9 | 1,014 | +9 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | simple codespace | 46 | +13 | 207 | +44 |
| extract | text runs | 32 | +1 | 194 | +0 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | font encoding | 22 | +1 | 29 | +1 |
| extract | marked content | 22 | +0 | 298 | +0 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | content syntax | 15 | -522 | 20 | -3,449 |
| extract | form | 13 | +0 | 28 | +0 |
| extract | differences | 9 | +3 | 14 | +3 |
| extract | actual text | 4 | -323 | 11 | -456 |
| decode | flate | 4 | +0 | 4 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 2 | +0 | 12 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
