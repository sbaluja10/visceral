# PDF text coverage

[Tested commit `053f0b1c3904`](https://github.com/sbaluja10/visceral/commit/053f0b1c390409febc7f1a51b937767b9a4ffa11) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52361420190) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**223 of 3,499 PDFs with text (6.37%)** matched both reference readers after removing only line breaks. This is 1.92% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`4ecea043b16e`](https://github.com/sbaluja10/visceral/compare/4ecea043b16ebafd48b2fe801183e2222eb5df12...053f0b1c390409febc7f1a51b937767b9a4ffa11).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 3,499 | +130 | 38,774 | +982 |
| Complete but blank | 568 | +0 | 1,053 | +0 |
| Failed | 7,530 | -130 | 76,445 | -982 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 223 | +0 | 808 | +1 |
| Agrees with both without whitespace | 1,835 | +6 | 22,002 | +57 |

The tagged reader uses compact cross-reference support and wide simple-font codespace repair. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**931 incomplete PDFs** still yielded 21,929 pages with text, including 16,528 after an earlier error. Of these PDFs, 207 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | missing map | 1,824 | +32 | 19,646 | +119 |
| open | malformed index | 853 | +0 | 22,956 | +0 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| extract | font metadata | 576 | +1 | 5,078 | +0 |
| extract | path scope | 539 | +9 | 8,156 | +0 |
| extract | content syntax | 533 | +1 | 3,443 | +0 |
| mapping | unmapped | 459 | -173 | 2,750 | -1,101 |
| extract | cmap malformed | 455 | +0 | 8,069 | +0 |
| extract | font selection | 363 | +0 | 366 | +0 |
| extract | actual text | 280 | +0 | 338 | +0 |
| extract | symbolic encoding | 128 | +0 | 553 | +0 |
| extract | font encoding | 120 | +0 | 131 | +0 |
| extract | cmap utf16 | 103 | +0 | 129 | +0 |
| extract | unsupported operator | 103 | +0 | 565 | +0 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap range | 81 | +0 | 85 | +0 |
| extract | cmap | 80 | +0 | 377 | +0 |
| extract | font resolution | 60 | +0 | 156 | +0 |
| extract | composite font | 54 | +0 | 813 | +0 |
| open | object load | 45 | +0 | 519 | +0 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 23 | +0 | 175 | +0 |
| extract | marked content | 21 | +0 | 115 | +0 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | form | 18 | +0 | 37 | +0 |
| open | hybrid index | 7 | +0 | 10 | +0 |
| extract | differences | 6 | +0 | 6 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | instruction | 1 | +0 | 1 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
