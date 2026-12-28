# PDF text coverage

[Tested commit `289a7eedafe4`](https://github.com/sbaluja10/visceral/commit/289a7eedafe4ec29ccd800dba3cb192957bb6f6d) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52304550956) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**192 of 2,736 PDFs with text (7.02%)** matched both reference readers after removing only line breaks. This is 1.66% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`cf0efd6d4674`](https://github.com/sbaluja10/visceral/compare/cf0efd6d46749e9df56e3c2919c47dc2c25d8bc5...289a7eedafe4ec29ccd800dba3cb192957bb6f6d).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 2,736 | +1,434 | 30,878 | +7,329 |
| Complete but blank | 567 | +98 | 1,052 | +115 |
| Failed | 8,294 | -1,532 | 84,342 | -7,444 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 192 | +78 | 724 | +86 |
| Agrees with both without whitespace | 1,482 | +736 | 19,340 | +4,038 |

The tagged reader uses compact cross-reference support. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

1,000 generated invoice controls passed separately. No PDF files or text are published.
