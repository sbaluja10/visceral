# PDF text coverage

[Tested commit `95de89613242`](https://github.com/sbaluja10/visceral/commit/95de89613242359b3a073d50ae92cb34fa22fe11) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52555039143) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**333 of 9,241 PDFs with text (3.60%)** matched both reference readers after removing only line breaks. This is 2.87% of all 11,597 PDFs. PyMuPDF and PDFium returned matching nonempty text on 790 of these PDFs (8.55%), the maximum possible match rate against both. See [character agreement](#character-agreement) for the size of the differences.

Changes since [`47bb89cda577`](https://github.com/sbaluja10/visceral/compare/47bb89cda577357bf5890a04fa051fbbfd9d0727...95de89613242359b3a073d50ae92cb34fa22fe11).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 9,241 | +0 | 104,165 | +0 |
| Complete but blank | 635 | +0 | 1,353 | +0 |
| Failed | 1,721 | +0 | 10,754 | +0 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 333 | +0 | 1,179 | +0 |
| Agrees with both without whitespace | 3,139 | +0 | 44,084 | +0 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, built-in encodings for bare Symbol and ZapfDingbats, explicit encoding for ToUnicode gaps, Adobe glyph sequences, Adobe CID maps for GB1 and Japan1, path recovery for empty fills, device colours, line width and leading clips, Type1C-confirmed WinAnsi, pdfTeX TS1, PSTricks Type 3 bullet, linearized tables and streams, classic /T at row start, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, font path CMapName headers, CMap wrapper capacities through 256, legacy CMap wrappers, counted Flate line endings (LF, CRLF or CR). A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. Only PDFs and pages with text can earn a whole-document or whole-page match.

### Character agreement

Each insertion, deletion or substitution costs one edit. We sum Levenshtein distances page by page and divide by the total reference characters to get the character error rate (CER). Agreement is 100% minus CER, with a minimum of 0%. The readers can disagree with each other.

| Reference | Text compared | Edits | Reference characters | CER | Agreement |
|---|---|---:|---:|---:|---:|
| PyMuPDF | Verbatim | 28,502,380 | 189,299,575 | 15.06% | 84.94% |
| PyMuPDF | Without CR/LF | 21,658,209 | 182,437,339 | 11.87% | 88.13% |
| PyMuPDF | Without whitespace | 404,154 | 159,808,281 | 0.25% | 99.75% |
| PDFium | Verbatim | 34,380,045 | 193,866,483 | 17.73% | 82.27% |
| PDFium | Without CR/LF | 25,276,287 | 184,644,087 | 13.69% | 86.31% |
| PDFium | Without whitespace | 1,575,705 | 159,922,402 | 0.99% | 99.01% |

Visceral completed 105,518 pages, including 1,353 blank pages. We exclude 10,754 failed pages. If Visceral’s output is empty after applying the selected whitespace rules, each remaining reference character counts as a deletion.

- PyMuPDF compared on 105,518 pages (0 excluded for Unicode errors).
- PDFium compared on 105,507 pages (11 excluded for Unicode errors).

### Checks against known text

These separate samples compare Visceral with the text used to create the PDF or with the publisher’s HTML. Missing results count as deleting the entire expected text.

| Sample | Exact matches | Missing | Edits | Expected characters | Character accuracy |
|---|---:|---:|---:|---:|---:|
| Generated invoices | 1,000 / 1,000 | 0 | 0 | 7,206,447 | 100.00% |
| Tables, equations and multilingual text | 36 / 36 | 0 | 0 | 1,392 | 100.00% |
| RFC abstracts | 9 / 10 | 1 | 423 | 3,481 | 87.85% |

Invoices ignore line breaks. The other generated files preserve the text in drawing order. The RFC comparison covers first-page abstracts only, ignoring whitespace and expanding Latin ligatures. These samples cannot establish accuracy on the public corpus.

### Why PDFs failed

**760 incomplete PDFs** still yielded 32,749 pages with text, including 22,727 after an earlier error. Of these PDFs, 251 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 901 | +0 | 5,205 | +0 |
| mapping | missing map | 85 | +0 | 333 | +0 |
| extract | cmap | 67 | +0 | 748 | +0 |
| open | malformed index | 60 | +0 | 282 | +0 |
| open | object load | 55 | +0 | 685 | +0 |
| open | document | 53 | +0 | 273 | +0 |
| mapping | outside codespace | 47 | +0 | 67 | +0 |
| extract | text runs | 45 | +0 | 198 | +0 |
| decode | flate | 43 | +0 | 861 | +0 |
| open | index limit | 40 | +0 | 681 | +0 |
| extract | cmap utf16 | 32 | +0 | 155 | +0 |
| extract | composite font | 31 | +0 | 104 | +0 |
| extract | font metadata | 31 | +0 | 31 | +0 |
| open | hybrid index | 26 | +0 | 39 | +0 |
| extract | font resolution | 24 | +0 | 171 | +0 |
| open | xref stream | 24 | +0 | 303 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | form | 22 | +0 | 61 | +0 |
| extract | simple codespace | 20 | +0 | 20 | +0 |
| extract | content syntax | 18 | +0 | 22 | +0 |
| extract | cmap range | 14 | +0 | 14 | +0 |
| extract | symbolic encoding | 11 | +0 | 15 | +0 |
| extract | differences | 10 | +0 | 19 | +0 |
| extract | font selection | 10 | +0 | 10 | +0 |
| extract | path scope | 9 | +0 | 26 | +0 |
| extract | unsupported operator | 9 | +0 | 67 | +0 |
| extract | actual text | 4 | +0 | 12 | +0 |
| extract | instruction | 3 | +0 | 12 | +0 |
| extract | cmap malformed | 2 | +0 | 22 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| extract | xobject | 1 | +0 | 3 | +0 |

No PDF files or text are published.
