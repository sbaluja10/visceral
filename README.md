# PDF text coverage

[Tested commit `b478054616d6`](https://github.com/sbaluja10/visceral/commit/b478054616d646dee6bcb1f27df1c1ced4c91aa3) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52508268051) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**241 of 4,479 PDFs with text (5.38%)** matched both reference readers after removing only line breaks. This is 2.08% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`952f5024458c`](https://github.com/sbaluja10/visceral/compare/952f5024458cccfc307eae8cfd781c80da38bb0e...b478054616d646dee6bcb1f27df1c1ced4c91aa3).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 4,479 | +128 | 64,234 | +9,515 |
| Complete but blank | 580 | +1 | 1,277 | +145 |
| Failed | 6,538 | -129 | 50,761 | -9,660 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 241 | +0 | 969 | +45 |
| Agrees with both without whitespace | 2,005 | +11 | 31,281 | +4,512 |

The tagged reader uses compact cross-reference support and wide simple-font codespace repair. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

### Why PDFs failed

**1,374 incomplete PDFs** still yielded 35,850 pages with text, including 25,365 after an earlier error. Of these PDFs, 377 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 1,028 | +71 | 6,129 | +704 |
| mapping | missing map | 743 | +31 | 6,785 | +1,576 |
| extract | cmap malformed | 702 | +163 | 16,441 | +5,943 |
| decode | flate | 643 | +0 | 1,060 | +0 |
| extract | font metadata | 638 | +23 | 5,601 | +269 |
| extract | content syntax | 536 | +0 | 3,458 | +15 |
| extract | font selection | 363 | +0 | 366 | +0 |
| extract | actual text | 286 | +3 | 404 | +59 |
| open | malformed index | 253 | -600 | 2,680 | -20,276 |
| extract | path scope | 209 | +97 | 1,174 | +429 |
| extract | unsupported operator | 179 | +44 | 1,323 | +404 |
| extract | symbolic encoding | 129 | +0 | 560 | +3 |
| extract | font encoding | 120 | +0 | 132 | +1 |
| extract | cmap utf16 | 104 | +0 | 147 | +16 |
| open | document | 96 | +0 | 573 | +0 |
| extract | cmap | 82 | +2 | 542 | +122 |
| extract | cmap range | 81 | +0 | 85 | +0 |
| extract | composite font | 65 | +0 | 854 | +0 |
| extract | font resolution | 60 | +0 | 156 | +0 |
| open | object load | 59 | +14 | 1,366 | +847 |
| extract | simple codespace | 33 | +0 | 163 | +0 |
| extract | text runs | 26 | +2 | 192 | +14 |
| open | hybrid index | 24 | +17 | 27 | +17 |
| extract | form | 23 | +3 | 48 | +9 |
| extract | marked content | 22 | +1 | 298 | +183 |
| mapping | outside codespace | 20 | +0 | 20 | +0 |
| extract | differences | 6 | +0 | 10 | +4 |
| open | xref stream | 4 | +0 | 36 | +0 |
| extract | instruction | 2 | +0 | 12 | +1 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| open | index limit | 1 | +0 | 103 | +0 |

1,000 generated invoice controls passed separately. No PDF files or text are published.
