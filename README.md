# PDF text coverage

[Tested commit `1a2aa33e4a08`](https://github.com/sbaluja10/visceral/commit/1a2aa33e4a084ecea810c1ad885cfe9cd744a779) · [Run and digests](https://github.com/sbaluja10/visceral/actions/runs/52562362061) · [History](https://github.com/sbaluja10/visceral/commits/pdf-coverage)

**338 of 9,380 PDFs with text (3.60%)** matched both reference readers after removing only line breaks. This is 2.91% of all 11,597 PDFs. PyMuPDF and PDFium returned matching nonempty text on 795 of these PDFs (8.48%), the maximum possible match rate against both. See [character agreement](#character-agreement) for the size of the differences.

Changes since [`95de89613242`](https://github.com/sbaluja10/visceral/compare/95de89613242359b3a073d50ae92cb34fa22fe11...1a2aa33e4a084ecea810c1ad885cfe9cd744a779).

| Outcome | PDFs | Change | Pages | Change |
|---|---:|---:|---:|---:|
| Total | 11,597 | +0 | 116,272 | +0 |
| Complete with text | 9,380 | +139 | 105,503 | +1,338 |
| Complete but blank | 639 | +4 | 1,361 | +8 |
| Failed | 1,578 | -143 | 9,408 | -1,346 |
| Agrees with both verbatim | 0 | +0 | 0 | +0 |
| Agrees with both without CR/LF | 338 | +5 | 1,186 | +7 |
| Agrees with both without whitespace | 3,151 | +12 | 44,261 | +177 |

The tagged reader uses compact cross-reference support, StandardEncoding for the twelve bare Latin Type 1 fonts, built-in encodings for bare Symbol and ZapfDingbats, explicit encoding for ToUnicode gaps, Adobe glyph sequences, Adobe CID maps for GB1 and Japan1, path recovery for empty fills, device colours, line width and leading clips, Type1C-confirmed WinAnsi, EC Typewriter, pdfTeX TS1, PSTricks bullet, hybrid indexes, linearized tables and streams, classic /T at row start, support for omitted descriptor Type, wide simple-font codespace repair, empty mapping blocks in populated ToUnicode maps, unmapped surrogate rows in BMP identity maps, legacy CIDSystemInfo headers, font path CMapName headers, CMap wrapper capacities through 256, legacy CMap wrappers, Flate LF before LF/CRLF, counted Flate line endings (LF, CRLF or CR). The reader profile changed since the previous run. A complete PDF needs every page to succeed with no missing character mappings. Pages count independently after errors. Only PDFs and pages with text can earn a whole-document or whole-page match.

### Character agreement

Each insertion, deletion or substitution costs one edit. We sum Levenshtein distances page by page and divide by the total reference characters to get the character error rate (CER). Agreement is 100% minus CER, with a minimum of 0%. The readers can disagree with each other.

| Reference | Text compared | Edits | Reference characters | CER | Agreement |
|---|---|---:|---:|---:|---:|
| PyMuPDF | Verbatim | 28,858,609 | 191,477,489 | 15.07% | 84.93% |
| PyMuPDF | Without CR/LF | 21,934,752 | 184,534,884 | 11.89% | 88.11% |
| PyMuPDF | Without whitespace | 413,852 | 161,635,046 | 0.26% | 99.74% |
| PDFium | Verbatim | 34,804,510 | 196,099,458 | 17.75% | 82.25% |
| PDFium | Without CR/LF | 25,593,908 | 186,768,721 | 13.70% | 86.30% |
| PDFium | Without whitespace | 1,601,745 | 161,753,451 | 0.99% | 99.01% |

Visceral completed 106,864 pages, including 1,361 blank pages. We exclude 9,408 failed pages. If Visceral’s output is empty after applying the selected whitespace rules, each remaining reference character counts as a deletion.

- PyMuPDF compared on 106,864 pages (0 excluded for Unicode errors).
- PDFium compared on 106,853 pages (11 excluded for Unicode errors).

### Checks against known text

These separate samples compare Visceral with the text used to create the PDF or with the publisher’s HTML. Missing results count as deleting the entire expected text.

| Sample | Exact matches | Missing | Edits | Expected characters | Character accuracy |
|---|---:|---:|---:|---:|---:|
| Generated invoices | 1,000 / 1,000 | 0 | 0 | 7,206,447 | 100.00% |
| Tables, equations and multilingual text | 36 / 36 | 0 | 0 | 1,392 | 100.00% |
| RFC abstracts | 9 / 10 | 1 | 423 | 3,481 | 87.85% |

Invoices ignore line breaks. The other generated files preserve the text in drawing order. The RFC comparison covers first-page abstracts only, ignoring whitespace and expanding Latin ligatures. These samples cannot establish accuracy on the public corpus.

### Why PDFs failed

**713 incomplete PDFs** still yielded 29,827 pages with text, including 21,082 after an earlier error. Of these PDFs, 221 failed on just one page.

Each PDF counts once at its first error. Each failed page counts under its own cause. If a file cannot open, its pages inherit the opening error.

| Stage | Reason | PDFs | Change | Pages | Change |
|---|---|---:|---:|---:|---:|
| mapping | unmapped | 807 | -94 | 4,610 | -595 |
| mapping | missing map | 86 | +1 | 334 | +1 |
| mapping | outside codespace | 71 | +24 | 217 | +150 |
| extract | cmap | 70 | +3 | 748 | +0 |
| open | malformed index | 60 | +0 | 282 | +0 |
| open | object load | 55 | +0 | 685 | +0 |
| open | document | 53 | +0 | 273 | +0 |
| extract | text runs | 45 | +0 | 198 | +0 |
| open | index limit | 40 | +0 | 681 | +0 |
| extract | cmap utf16 | 32 | +0 | 155 | +0 |
| extract | composite font | 31 | +0 | 104 | +0 |
| extract | font metadata | 31 | +0 | 31 | +0 |
| open | xref stream | 24 | +0 | 303 | +0 |
| extract | marked content | 23 | +0 | 299 | +0 |
| extract | form | 20 | -2 | 54 | -7 |
| extract | simple codespace | 20 | +0 | 20 | +0 |
| open | hybrid index | 19 | -7 | 29 | -10 |
| extract | content syntax | 18 | +0 | 22 | +0 |
| extract | cmap range | 14 | +0 | 21 | +7 |
| extract | font selection | 10 | +0 | 10 | +0 |
| extract | path scope | 10 | +1 | 26 | +0 |
| extract | symbolic encoding | 9 | -2 | 13 | -2 |
| extract | unsupported operator | 9 | +0 | 67 | +0 |
| extract | actual text | 4 | +0 | 12 | +0 |
| extract | differences | 4 | -6 | 13 | -6 |
| decode | flate | 3 | -40 | 3 | -858 |
| extract | font resolution | 3 | -21 | 145 | -26 |
| extract | instruction | 3 | +0 | 12 | +0 |
| extract | cmap malformed | 2 | +0 | 22 | +0 |
| decode | decode limit | 1 | +0 | 16 | +0 |
| extract | xobject | 1 | +0 | 3 | +0 |

No PDF files or text are published.
