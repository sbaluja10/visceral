# PDF text coverage

[Tested commit `89972ea46022`](https://github.com/sbaluja10/visceral/commit/89972ea46022a78d400d5b7e206b30fdc465fbe3) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52517399446) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**278 of 7,003 PDFs with text (3.97%)** matched both reference readers after removing only line breaks. This is 2.40% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`77a2dc01d8cc`](https://github.com/sbaluja10/visceral/compare/77a2dc01d8cc9bf31fceb53e8b34b36d3920c3bb...89972ea46022a78d400d5b7e206b30fdc465fbe3).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 7,003 | +1,426 | 90,698 | +8,097 |
| Complete but blank | 606 | +1 | 1,305 | +1 |
| Failed | 3,988 | -1,427 | 24,269 | -8,098 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 278 | +15 | 1,058 | +26 |
| Agrees with both without whitespace | 2,718 | +410 | 40,764 | +1,688 |

The tagged reader uses compact cross-reference support, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, counted Flate line endings (LF, CRLF or CR). A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,364 incomplete PDFs** still yielded 42,282 pages with text, including 31,314 after an earlier error. Of these PDFs, 385 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,334 | +98 | 7,421 | +870 |
| mapping | missing map | 367 | -897 | 1,491 | -8,204 |
| extract | unsupported operator | 330 | +14 | 1,856 | +8 |
| extract | font metadata | 326 | +27 | 2,425 | +1 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| extract | path scope | 235 | +7 | 1,204 | +0 |
| extract | symbolic encoding | 179 | +9 | 961 | +6 |
| extract | cmap | 140 | +32 | 820 | +32 |
| extract | cmap utf16 | 127 | +2 | 239 | +0 |
| extract | cmap range | 111 | +7 | 115 | +7 |
| open | document | 96 | +0 | 573 | +0 |
| extract | composite font | 80 | +3 | 872 | +3 |
| extract | cmap malformed | 74 | +0 | 1,014 | +0 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | simple codespace | 47 | +1 | 207 | +0 |
| mapping | outside codespace | 36 | +16 | 39 | +19 |
| extract | text runs | 36 | +4 | 194 | +0 |
| extract | font selection | 32 | -492 | 32 | -573 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | marked content | 23 | +1 | 299 | +1 |
| extract | font encoding | 22 | +0 | 29 | +0 |
| extract | content syntax | 16 | +1 | 20 | +0 |
| extract | form | 13 | +0 | 28 | +0 |
| extract | differences | 10 | +1 | 24 | +10 |
| extract | actual text | 4 | +0 | 11 | +0 |
| decode | flate | 4 | +0 | 4 | +0 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | font resolution | 2 | -261 | 151 | -278 |
| extract | instruction | 2 | +0 | 12 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
