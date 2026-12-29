# PDF text coverage

[Tested commit `952f5024458c`](https://github.com/sbaluja10/visceral/commit/952f5024458cccfc307eae8cfd781c80da38bb0e) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52506922975) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**241 of 4,351 PDFs with text (5.54%)** matched both reference readers after removing only line breaks. This is 2.08% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`9a8ee4ee79fc`](https://github.com/sbaluja10/visceral/compare/9a8ee4ee79fcb2b845a12b681c844a7eda0f1643...952f5024458cccfc307eae8cfd781c80da38bb0e).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 4,351 | +204 | 54,719 | +3,363 |
| Complete but blank | 579 | +11 | 1,132 | +79 |
| Failed | 6,667 | -215 | 60,421 | -3,442 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 241 | +10 | 924 | +70 |
| Agrees with both without whitespace | 1,994 | +51 | 26,769 | +1,803 |

The tagged reader uses compact cross-reference support and wide simple-font codespace repair. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,164 incomplete PDFs** still yielded 28,449 pages with text, including 20,192 after an earlier error. Of these PDFs, 345 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 957 | +48 | 5,425 | +438 |
| open | malformed index | 853 | +0 | 22,956 | +0 |
| mapping | missing map | 712 | +46 | 5,209 | +382 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| extract | font metadata | 615 | +25 | 5,332 | +254 |
| extract | cmap malformed | 539 | +84 | 10,498 | +2,429 |
| extract | content syntax | 536 | +0 | 3,443 | +0 |
| extract | font selection | 363 | +0 | 366 | +0 |
| extract | actual text | 283 | +3 | 345 | +7 |
| extract | unsupported operator | 135 | +30 | 919 | +354 |
| extract | symbolic encoding | 129 | +1 | 557 | +4 |
| extract | font encoding | 120 | +0 | 131 | +0 |
| extract | path scope | 112 | -466 | 745 | -7,411 |
| extract | cmap utf16 | 104 | +1 | 131 | +2 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap range | 81 | +0 | 85 | +0 |
| extract | cmap | 80 | +0 | 420 | +43 |
| extract | composite font | 65 | +11 | 854 | +41 |
| extract | font resolution | 60 | +0 | 156 | +0 |
| open | object load | 45 | +0 | 519 | +0 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 24 | +1 | 178 | +3 |
| extract | marked content | 21 | +0 | 115 | +0 |
| extract | form | 20 | +0 | 39 | +2 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| open | hybrid index | 7 | +0 | 10 | +0 |
| extract | differences | 6 | +0 | 6 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 2 | +1 | 11 | +10 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
