# Historical extraction results

These measurements describe the linked parser revision. See the [crawler guide](crawler.md) to try the current checkout.

[Parser b339b30](https://github.com/sbaluja10/visceral/commit/b339b30d02b819e0968e46dea65afb7eb89172cc) · [Latest coverage report](https://github.com/sbaluja10/visceral/tree/pdf-coverage)

## Accuracy against known text

An **exact match** means Visceral recovered all the expected text in order, with nothing extra.
For **character accuracy**, we count the fewest insertions, deletions and substitutions needed to match the expected text. We divide that count by the expected character count and subtract the error rate from 100%.

| Test | Exact matches | Character accuracy | What we compare |
|---|---:|---:|---|
| Generated invoices | 1,000 / 1,000 | **100%** | 7,206,447 characters from the original invoice rows, preserving spaces and page boundaries but ignoring line breaks. |
| Generated tables, equations and multilingual text | 36 / 36 | **100%** | 1,392 characters in drawing order, including spaces, symbols and ligatures, across six embedded fonts. |
| Published RFC abstracts | 9 / 10 | **87.85%** | 3,481 characters from the RFC Editor’s HTML abstracts versus the corresponding PDF abstracts, ignoring whitespace and expanding ligatures such as ﬁ to fi. |

Visceral could not open [RFC 9000](https://www.rfc-editor.org/rfc/rfc9000.pdf). Its 423 missing characters account for all the errors in the RFC sample.
These [known-text tests](../tests/ci/README.md#checks-against-known-text) measure accuracy only on the samples above.

## Coverage on 11,597 public PDFs

The [public corpus](../tests/ci/README.md#follow-coverage-after-each-merge) contains 6,597 TeX Live documents and 5,000 DocLayNet PDFs.

| Metric | Result | What counts |
|---|---:|---|
| PDFs with text | **68.17%** | 7,906 of 11,597 PDFs completed every page without missing character mappings and returned some text. |
| Pages with text | **81.60%** | 94,880 of 116,272 pages returned text, including successful pages in partially readable PDFs. |

## Agreement with other readers

The public corpus has no verified transcripts. These scores measure how closely Visceral matches PyMuPDF and PDFium. The readers can disagree with each other.

| Character agreement | Pages compared | All characters | Ignore line breaks | Ignore all whitespace |
|---|---:|---:|---:|---:|
| Visceral vs PyMuPDF | 96,208 | 85.00% | 88.17% | **99.80%** |
| Visceral vs PDFium | 96,202 | 82.37% | 86.37% | **99.10%** |

We count character edits page by page and divide the total by the number of characters from each reader. Agreement is 100% minus that error rate.
Visceral reads encoded text in drawing order. Other readers can infer spaces and line breaks from the positions of letters, which explains much of the gap between columns.
We include 1,328 completed blank pages and exclude 20,064 failed pages. PDFium could not decode six additional pages.

**Whole-PDF match was 4.10%** (324 of 7,906 PDFs with text). Every page must match both readers after removing only line breaks. One extra space makes the whole PDF a mismatch.
PyMuPDF and PDFium returned matching nonempty text on only 773 of those PDFs, so **9.78% was the highest possible score** on this test.
