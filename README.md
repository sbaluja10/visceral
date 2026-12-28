# PDF text coverage

[Tested commit `3f08b344fa81`](https://github.com/sbaluja10/visceral/commit/3f08b344fa81a6b91a16dfab3c4e14ab762901d4) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52329080491) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**200 of 2,997 PDFs with text (6.67%)** matched both reference readers after removing only line breaks. This is 1.72% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`575e8d9f3208`](https://github.com/sbaluja10/visceral/compare/575e8d9f320837f5872c70b382631fdbacda2da2...3f08b344fa81a6b91a16dfab3c4e14ab762901d4).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 2,997 | +261 | 37,420 | +6,542 |
| Complete but blank | 567 | +0 | 1,052 | +0 |
| Failed | 8,033 | -261 | 77,800 | -6,542 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 200 | +8 | 784 | +60 |
| Agrees with both without whitespace | 1,576 | +94 | 21,692 | +2,352 |

The tagged reader uses compact cross-reference support. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**994 incomplete PDFs** still yielded 21,918 pages with text, including 16,850 after an earlier error. Of these PDFs, 201 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | missing map | 1,790 | +703 | 19,517 | +5,779 |
| open | malformed index | 853 | +0 | 22,956 | +0 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| mapping | unmapped | 632 | +520 | 3,851 | +2,915 |
| extract | font metadata | 575 | -1,100 | 5,078 | -13,152 |
| extract | content syntax | 532 | +14 | 3,443 | +29 |
| extract | path scope | 530 | +25 | 8,156 | +40 |
| extract | cmap range | 505 | +1 | 518 | +7 |
| extract | cmap malformed | 455 | +4 | 8,069 | +28 |
| extract | font selection | 346 | +0 | 349 | +0 |
| extract | actual text | 253 | +6 | 311 | +6 |
| extract | symbolic encoding | 128 | -364 | 552 | -2,082 |
| extract | font encoding | 120 | +1 | 131 | +1 |
| extract | cmap utf16 | 103 | +0 | 129 | +0 |
| extract | unsupported operator | 102 | +4 | 564 | +34 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap | 79 | +1 | 376 | +79 |
| extract | font resolution | 60 | +0 | 156 | +1 |
| extract | composite font | 54 | +0 | 813 | +0 |
| open | object load | 45 | +0 | 519 | +0 |
| extract | simple codespace | 33 | +7 | 163 | +88 |
| extract | text runs | 23 | +0 | 175 | +0 |
| extract | marked content | 21 | +2 | 115 | +2 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | form | 18 | +4 | 37 | +10 |
| open | hybrid index | 7 | +0 | 10 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | differences | 3 | -89 | 3 | -327 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | instruction | 1 | +0 | 1 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
