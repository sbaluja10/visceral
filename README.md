# PDF text coverage

[Tested commit `cf0efd6d4674`](https://github.com/sbaluja10/visceral/commit/cf0efd6d46749e9df56e3c2919c47dc2c25d8bc5) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52304427930) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**114 of 1,302 PDFs with text (8.76%)** matched both reference readers after removing only line breaks. This is 0.98% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`8b6b52ffc749`](https://github.com/sbaluja10/visceral/compare/8b6b52ffc749c71eac00650697826dc17c97b02a...cf0efd6d46749e9df56e3c2919c47dc2c25d8bc5).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 1,302 | +439 | 23,549 | +764 |
| Complete but blank | 469 | +125 | 937 | +167 |
| Failed | 9,826 | -564 | 91,786 | -931 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 114 | +85 | 638 | +86 |
| Agrees with both without whitespace | 746 | +244 | 15,302 | +394 |

The tagged reader uses compact cross-reference support. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

1,000 generated invoice controls passed separately. No PDF files or text are published.
