# PDF text coverage

[Tested commit `613621b7b367`](https://github.com/sbaluja10/visceral/commit/613621b7b36774eaf18d21bec8e6354afd86f680) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52511020477) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**259 of 5,215 PDFs with text (4.97%)** matched both reference readers after removing only line breaks. This is 2.23% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`b478054616d6`](https://github.com/sbaluja10/visceral/compare/b478054616d646dee6bcb1f27df1c1ced4c91aa3...613621b7b36774eaf18d21bec8e6354afd86f680).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 5,215 | +736 | 78,901 | +14,667 |
| Complete but blank | 603 | +23 | 1,301 | +24 |
| Failed | 5,779 | -759 | 36,070 | -14,691 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 259 | +18 | 1,024 | +55 |
| Agrees with both without whitespace | 2,243 | +238 | 38,243 | +6,962 |

The tagged reader uses compact cross-reference support, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,530 incomplete PDFs** still yielded 44,677 pages with text, including 32,361 after an earlier error. Of these PDFs, 430 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,071 | +43 | 5,869 | -260 |
| mapping | missing map | 858 | +115 | 7,658 | +873 |
| extract | font metadata | 647 | +9 | 5,625 | +24 |
| extract | content syntax | 537 | +1 | 3,469 | +11 |
| extract | font selection | 510 | +147 | 591 | +225 |
| extract | actual text | 327 | +41 | 467 | +63 |
| open | malformed index | 253 | +0 | 2,680 | +0 |
| extract | font resolution | 250 | +190 | 416 | +260 |
| extract | path scope | 221 | +12 | 1,191 | +17 |
| extract | unsupported operator | 202 | +23 | 1,701 | +378 |
| extract | symbolic encoding | 129 | +0 | 560 | +0 |
| extract | cmap utf16 | 119 | +15 | 233 | +86 |
| extract | cmap | 103 | +21 | 780 | +238 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap range | 81 | +0 | 85 | +0 |
| extract | composite font | 69 | +4 | 861 | +7 |
| extract | cmap malformed | 65 | -637 | 1,005 | -15,436 |
| open | object load | 59 | +0 | 1,366 | +0 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 31 | +5 | 194 | +2 |
| open | hybrid index | 24 | +0 | 27 | +0 |
| extract | marked content | 22 | +0 | 298 | +0 |
| extract | font encoding | 21 | -99 | 28 | -104 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | form | 13 | -10 | 28 | -20 |
| extract | differences | 6 | +0 | 11 | +1 |
| decode | flate | 4 | -639 | 4 | -1,056 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 2 | +0 | 12 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
