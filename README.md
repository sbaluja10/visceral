# PDF text coverage

[Tested commit `4ecea043b16e`](https://github.com/sbaluja10/visceral/commit/4ecea043b16ebafd48b2fe801183e2222eb5df12) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52331527744) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**223 of 3,369 PDFs with text (6.62%)** matched both reference readers after removing only line breaks. This is 1.92% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`3f08b344fa81`](https://github.com/sbaluja10/visceral/compare/3f08b344fa81a6b91a16dfab3c4e14ab762901d4...4ecea043b16ebafd48b2fe801183e2222eb5df12).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 3,369 | +372 | 37,792 | +372 |
| Complete but blank | 568 | +1 | 1,053 | +1 |
| Failed | 7,660 | -373 | 77,427 | -373 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 223 | +23 | 807 | +23 |
| Agrees with both without whitespace | 1,829 | +253 | 21,945 | +253 |

The tagged reader uses compact cross-reference support and wide simple-font codespace repair. The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**994 incomplete PDFs** still yielded 21,918 pages with text, including 16,850 after an earlier error. Of these PDFs, 201 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | missing map | 1,792 | +2 | 19,527 | +10 |
| open | malformed index | 853 | +0 | 22,956 | +0 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| mapping | unmapped | 632 | +0 | 3,851 | +0 |
| extract | font metadata | 575 | +0 | 5,078 | +0 |
| extract | content syntax | 532 | +0 | 3,443 | +0 |
| extract | path scope | 530 | +0 | 8,156 | +0 |
| extract | cmap malformed | 455 | +0 | 8,069 | +0 |
| extract | font selection | 363 | +17 | 366 | +17 |
| extract | actual text | 280 | +27 | 338 | +27 |
| extract | symbolic encoding | 128 | +0 | 553 | +1 |
| extract | font encoding | 120 | +0 | 131 | +0 |
| extract | cmap utf16 | 103 | +0 | 129 | +0 |
| extract | unsupported operator | 103 | +1 | 565 | +1 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap range | 81 | -424 | 85 | -433 |
| extract | cmap | 80 | +1 | 377 | +1 |
| extract | font resolution | 60 | +0 | 156 | +0 |
| extract | composite font | 54 | +0 | 813 | +0 |
| open | object load | 45 | +0 | 519 | +0 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 23 | +0 | 175 | +0 |
| extract | marked content | 21 | +0 | 115 | +0 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | form | 18 | +0 | 37 | +0 |
| open | hybrid index | 7 | +0 | 10 | +0 |
| extract | differences | 6 | +3 | 6 | +3 |
| open | xref stream | 4 | +0 | 36 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | instruction | 1 | +0 | 1 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
