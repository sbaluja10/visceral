# PDF text coverage

[Tested commit `8b6b52ffc749`](https://github.com/sbaluja10/visceral/commit/8b6b52ffc749c71eac00650697826dc17c97b02a) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52298378009) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**29 of 863 PDFs with text (3.36%)** matched both reference readers after removing only line breaks. This is 0.25% of all 11,597 PDFs. These rates measure whole-document agreement. Character accuracy is unknown.

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | — | 116,272 | — |
| Complete with text | 863 | — | 22,785 | — |
| Complete but blank | 344 | — | 770 | — |
| Failed | 10,390 | — | 92,717 | — |
| Agrees with both verbatim | 0 | — | 0 | — |
| Agrees with both without CR/LF | 29 | — | 552 | — |
| Agrees with both without whitespace | 502 | — | 14,908 | — |

The tagged reader uses compact cross-reference support. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. The percentages exclude blank output from the numerator. Agreement with PyMuPDF and PDFium measures text consistency. A single character can change the result for a whole PDF.

1,000 generated invoice controls passed separately. No PDF files or text are published.
