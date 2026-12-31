# PDF text coverage

[Tested commit `d70f9d9a942d`](https://github.com/sbaluja10/visceral/commit/d70f9d9a942de5c1060d31979e5d58f6f2823d1e) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52975026472) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**338 of 9,392 PDFs with text (3.60%)** matched both reference readers after removing only line breaks. This is 2.91% of all 11,597 PDFs. PyMuPDF and PDFium returned matching nonempty text on 795 of these PDFs (8.46%), the maximum possible match rate against both. See [character agreement](#character-agreement) for the size of the differences.

Changes since [`eb81ded8f3b6`](https://github.com/sbaluja10/visceral/compare/eb81ded8f3b6f3ffc6798b2ad6daa68cbba1684e...d70f9d9a942de5c1060d31979e5d58f6f2823d1e).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 9,392 | +12 | 105,560 | +57 |
| Complete but blank | 640 | +1 | 1,362 | +1 |
| Failed | 1,565 | -13 | 9,350 | -58 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 338 | +0 | 1,186 | +0 |
| Agrees with both without whitespace | 3,159 | +8 | 44,273 | +12 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, built-in encodings for bare Symbol and ZapfDingbats, explicit encoding for ToUnicode gaps, Adobe glyph sequences, Adobe CID maps for GB1 and Japan1, path recovery for empty fills, device colours, line width and leading clips, Type1C-confirmed WinAnsi, EC Typewriter, pdfTeX TS1, PSTricks bullet, hybrid indexes, linearized tables and streams, classic /T at row start, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, font path CMapName headers, CMap wrapper capacities through 256, legacy CMap wrappers, Flate LF before LF/CRLF, counted Flate line endings (LF, CRLF or CR). A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. Only PDFs and pages with text can earn a whole-document or whole-page match.

### Character agreement

Each insertion, deletion or substitution costs one edit. We sum Levenshtein distances page by page and divide by the total reference characters to get the character error rate (CER). Agreement is 100% minus CER, with a minimum of 0%. The readers can disagree with each other.

| Reference | Text compared | Edits | Reference characters | CER | Agreement |
|---|---|---:|---:|---:|---:|
| PyMuPDF | Verbatim | 28,872,930 | 191,568,165 | 15.07% | 84.93% |
| PyMuPDF | Without CR/LF | 21,946,472 | 184,622,954 | 11.89% | 88.11% |
| PyMuPDF | Without whitespace | 415,693 | 161,709,740 | 0.26% | 99.74% |
| PDFium | Verbatim | 34,819,824 | 196,190,877 | 17.75% | 82.25% |
| PDFium | Without CR/LF | 25,605,606 | 186,856,378 | 13.70% | 86.30% |
| PDFium | Without whitespace | 1,603,795 | 161,828,697 | 0.99% | 99.01% |

Visceral completed 106,922 pages, including 1,362 blank pages. We exclude 9,350 failed pages. If Visceral’s output is empty after applying the selected whitespace rules, each remaining reference character counts as a deletion.

- PyMuPDF compared on 106,922 pages (0 excluded for Unicode errors).
- PDFium compared on 106,911 pages (11 excluded for Unicode errors).

### Checks against known text

These separate samples compare Visceral with the text used to create the PDF or with the publisher’s HTML. Missing results count as deleting the entire expected text.

| Sample | Exact matches | Missing | Edits | Expected characters | Character accuracy |
|---|---:|---:|---:|---:|---:|
| Generated invoices | 1,000 / 1,000 | 0 | 0 | 7,206,447 | 100.00% |
| Tables, equations and multilingual text | 36 / 36 | 0 | 0 | 1,392 | 100.00% |
| RFC abstracts | 9 / 10 | 1 | 423 | 3,481 | 87.85% |

Invoices ignore line breaks. The other generated files preserve the text in drawing order. The RFC comparison covers first-page abstracts only, ignoring whitespace and expanding Latin ligatures. These samples cannot establish accuracy on the public corpus.

### Why PDFs failed

**719 incomplete PDFs** still yielded 29,860 pages with text, including 21,104 after an earlier error. Of these PDFs, 221 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 807 | +0 | 4,614 | +4 |
| mapping | missing map | 89 | +3 | 346 | +12 |
| mapping | outside codespace | 77 | +6 | 249 | +32 |
| extract | cmap | 70 | +0 | 748 | +0 |
| open | object load | 55 | +0 | 685 | +0 |
| open | document | 46 | -7 | 228 | -45 |
| extract | text runs | 45 | +0 | 198 | +0 |
| open | malformed index | 42 | -18 | 144 | -138 |
| open | index limit | 41 | +1 | 692 | +11 |
| extract | cmap utf16 | 32 | +0 | 155 | +0 |
| extract | composite font | 31 | +0 | 104 | +0 |
| extract | font metadata | 31 | +0 | 31 | +0 |
| open | xref stream | 24 | +0 | 303 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | cmap range | 21 | +7 | 28 | +7 |
| extract | form | 20 | +0 | 54 | +0 |
| extract | simple codespace | 20 | +0 | 20 | +0 |
| extract | content syntax | 18 | +0 | 22 | +0 |
| open | hybrid index | 17 | -2 | 17 | -12 |
| extract | symbolic encoding | 11 | +2 | 89 | +76 |
| extract | font selection | 10 | +0 | 10 | +0 |
| extract | path scope | 10 | +0 | 26 | +0 |
| extract | actual text | 4 | +0 | 12 | +0 |
| extract | differences | 4 | +0 | 13 | +0 |
| decode | flate | 3 | +0 | 3 | +0 |
| extract | font resolution | 3 | +0 | 146 | +1 |
| extract | instruction | 3 | +0 | 12 | +0 |
| extract | xobject | 3 | +2 | 5 | +2 |
| extract | cmap malformed | 2 | +0 | 22 | +0 |
| extract | unsupported operator | 2 | -7 | 59 | -8 |
| decode | decode limit | 1 | +0 | 16 | +0 |

No PDF files or text are published.
