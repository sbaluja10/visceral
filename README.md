# PDF text coverage

[Tested commit `8afe0d6cbb09`](https://github.com/sbaluja10/visceral/commit/8afe0d6cbb0942ba57da5ba730c1f8ed9e41452e) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52323431074) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**192 of 2,736 PDFs with text (7.02%)** matched both reference readers after removing only line breaks. This is 1.66% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

Changes since [`289a7eedafe4`](https://github.com/sbaluja10/visceral/compare/289a7eedafe4ec29ccd800dba3cb192957bb6f6d...8afe0d6cbb0942ba57da5ba730c1f8ed9e41452e).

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

1,000 generated invoice controls passed separately. No PDF files or text are published.
