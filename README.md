# PDF text coverage

[Tested commit `575e8d9f3208`](https://github.com/sbaluja10/visceral/commit/575e8d9f320837f5872c70b382631fdbacda2da2) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52326492732) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**192 of 2,736 PDFs with text (7.02%)** matched both reference readers after removing only line breaks. This is 1.66% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`8afe0d6cbb09`](https://github.com/sbaluja10/visceral/compare/8afe0d6cbb0942ba57da5ba730c1f8ed9e41452e...575e8d9f320837f5872c70b382631fdbacda2da2).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 2,736 | +0 | 30,878 | +0 |
| Complete but blank | 567 | +0 | 1,052 | +0 |
| Failed | 8,294 | +0 | 84,342 | +0 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 192 | +0 | 724 | +0 |
| Agrees with both without whitespace | 1,482 | +0 | 19,340 | +0 |

The tagged reader uses compact cross-reference support. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**472 incomplete PDFs** still yielded 15,985 pages with text, including 11,544 after an earlier error. Of these PDFs, 126 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| extract | font metadata | 1,675 | — | 18,230 | — |
| mapping | missing map | 1,087 | — | 13,738 | — |
| open | malformed index | 853 | — | 22,956 | — |
| decode | flate | 643 | — | 1,060 | — |
| extract | content syntax | 518 | — | 3,414 | — |
| extract | path scope | 505 | — | 8,116 | — |
| extract | cmap range | 504 | — | 511 | — |
| extract | symbolic encoding | 492 | — | 2,634 | — |
| extract | cmap malformed | 451 | — | 8,041 | — |
| extract | font selection | 346 | — | 349 | — |
| extract | actual text | 247 | — | 305 | — |
| extract | font encoding | 119 | — | 130 | — |
| mapping | unmapped | 112 | — | 936 | — |
| extract | cmap utf16 | 103 | — | 129 | — |
| extract | unsupported operator | 98 | — | 530 | — |
| open | document | 96 | — | 573 | — |
| extract | differences | 92 | — | 330 | — |
| extract | cmap | 78 | — | 297 | — |
| extract | font resolution | 60 | — | 155 | — |
| extract | composite font | 54 | — | 813 | — |
| open | object load | 45 | — | 519 | — |
| extract | simple codespace | 26 | — | 75 | — |
| extract | text runs | 23 | — | 175 | — |
| mapping | outside codespace | 20 | — | 20 | — |
| extract | marked content | 19 | — | 113 | — |
| extract | form | 14 | — | 27 | — |
| open | hybrid index | 7 | — | 10 | — |
| open | xref stream | 4 | — | 36 | — |
| decode | decode limit | 1 | — | 16 | — |
| open | index limit | 1 | — | 103 | — |
| extract | instruction | 1 | — | 1 | — |

1,000 generated invoice controls passed separately. No PDF files or text are published.
