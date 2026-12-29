# PDF text coverage

[Tested commit `e67bb1db0f54`](https://github.com/sbaluja10/visceral/commit/e67bb1db0f548aa68a544ec54ef3ef23f40dc775) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52483734195) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**231 of 4,147 PDFs with text (5.57%)** matched both reference readers after removing only line breaks. This is 1.99% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`4594e4b9b17a`](https://github.com/sbaluja10/visceral/compare/4594e4b9b17a640982cd3e0000c1cdf152317170...e67bb1db0f548aa68a544ec54ef3ef23f40dc775).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 4,147 | +648 | 51,356 | +12,582 |
| Complete but blank | 568 | +0 | 1,053 | +0 |
| Failed | 6,882 | -648 | 63,863 | -12,582 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 231 | +8 | 854 | +46 |
| Agrees with both without whitespace | 1,943 | +108 | 24,966 | +2,964 |

The tagged reader uses compact cross-reference support and wide simple-font codespace repair. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,240 incomplete PDFs** still yielded 29,979 pages with text, including 21,980 after an earlier error. Of these PDFs, 335 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 909 | +450 | 4,987 | +2,237 |
| open | malformed index | 853 | +0 | 22,956 | +0 |
| mapping | missing map | 666 | -1,158 | 4,827 | -14,819 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| extract | font metadata | 590 | +14 | 5,078 | +0 |
| extract | path scope | 578 | +39 | 8,156 | +0 |
| extract | content syntax | 536 | +3 | 3,443 | +0 |
| extract | cmap malformed | 455 | +0 | 8,069 | +0 |
| extract | font selection | 363 | +0 | 366 | +0 |
| extract | actual text | 280 | +0 | 338 | +0 |
| extract | symbolic encoding | 128 | +0 | 553 | +0 |
| extract | font encoding | 120 | +0 | 131 | +0 |
| extract | unsupported operator | 105 | +2 | 565 | +0 |
| extract | cmap utf16 | 103 | +0 | 129 | +0 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap range | 81 | +0 | 85 | +0 |
| extract | cmap | 80 | +0 | 377 | +0 |
| extract | font resolution | 60 | +0 | 156 | +0 |
| extract | composite font | 54 | +0 | 813 | +0 |
| open | object load | 45 | +0 | 519 | +0 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 23 | +0 | 175 | +0 |
| extract | marked content | 21 | +0 | 115 | +0 |
| extract | form | 20 | +2 | 37 | +0 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| open | hybrid index | 7 | +0 | 10 | +0 |
| extract | differences | 6 | +0 | 6 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |
| extract | instruction | 1 | +0 | 1 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
