# PDF 1.7 coverage

[ISO 32000-1:2008](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf) is the source of the syntax rules. The rows below track the initial scope. No row claims full conformance to its clause.

| Clause | Concrete examples or tests | Finite model | Parser refinement |
| --- | --- | --- | --- |
| 7.2.2 Tables 1–2, character classes | [All 256 bytes](../tests/specification/byte_class_tests.blood) | Lexical boundaries from a gap | [Proved for all three predicates](../tests/verification/byte_class_tests.blood) |
| 7.2.2, 7.3.3–5, [plain tokens](#plain-tokens) | [Greeting, adjacent delimiters, binary separators and rejected inputs](../tests/specification/plain_tests.blood) | Plain token grammar | [Transition and EOF checks](../tests/verification/plain_refinement_tests.blood) |
| 7.2.2–3 Token boundaries and comments | [Separators, adjacency, binary data, literal handoff, truncation](../tests/specification/boundary_tests.blood) | Lexical boundaries | [Proved for the scanner step](../tests/verification/README.md#scanner-refinement). [Replays and fuzzing](../tests/fuzz/boundary_tests.blood) check ranges. |
| 7.2–3, 7.8.2 [Content tokens](#content-tokens) | [Spans, values, errors and EOF](../tests/specification/content_tests.blood) | [Bounded token sequences](../tests/verification/content_model_tests.blood) | [Dispatch through reader handoff](../tests/verification/README.md#content-token-refinement) |
| 7.8.2, 9.4 [Content pipeline](#content-pipeline) | [Groups and failures](../tests/specification/pipeline_tests.blood), [bounded streams to text instructions](../tests/specification/page_content_tests.blood) | [Numeric operand grouping](../tests/verification/pipeline_model_tests.blood) | [Grouping through EOF or rejection](../tests/verification/README.md#pipeline-refinement) |
| 7.8.2, 8.2–4, 9.3–4 [Decoded profiles](#content-pipeline) | [Mixed graphics and text, limits and errors](../tests/specification/extended_pipeline_tests.blood) | [Two profiles, three contexts and up to seven numbers](../tests/verification/profile_model_tests.blood) | [Complete numeric calls in both profiles](../tests/verification/README.md#pipeline-profiles) |
| 8.4.3.6, 8.4.4 [Line dash patterns](#line-dash-patterns) | [Lengths, phases, resets, scope and bounds](../tests/specification/dash_tests.blood) | [Arrays up to three items, four phases and both profiles](../tests/verification/dash_model_tests.blood) | [2,040 complete calls](../tests/verification/README.md#dash-refinement) |
| 7.3.3 Numbers | [All eleven ISO spellings, limits and failures](../tests/specification/number_tests.blood) | [Complete tokens up to five bytes over six symbols](../tests/verification/number_tests.blood) | [9,331 calls](../tests/verification/number_refinement_tests.blood) |
| 7.3.4.2 Literal strings | [Nested, escaped, binary, CRLF, continued and octal](../tests/specification/literal_tests.blood) | [Literal strings](../tests/verification/README.md#literal-strings) | [Byte and EOF transitions at depths 1–3](../tests/verification/README.md#literal-refinement) |
| 7.3.4.3 [Hexadecimal strings](#hexadecimal-strings) | [Odd digit, whitespace, binary data, offsets and errors](../tests/specification/hex_string_tests.blood) | [Bodies up to three bytes](../tests/verification/hex_string_tests.blood) | [11,312 calls](../tests/verification/hex_string_refinement_tests.blood) |
| 7.3.5 [Names](#name-objects) | [Font escapes, boundaries, all byte values and errors](../tests/specification/name_tests.blood) | [Up to four bytes after the slash, three capacities](../tests/verification/name_tests.blood) | [14,043 calls](../tests/verification/name_refinement_tests.blood) |
| 7.3.6, 9.4.3 [TJ arrays](#tj-arrays) | [Order, spans, precision, failures and capacity](../tests/specification/tj_tests.blood) | [Up to three elements](../tests/verification/tj_model_tests.blood) | [936 calls with supplied strings](../tests/verification/README.md#tj-array-refinement) |
| 7.3.6–7, 7.3.9–10 [Dictionaries and references](#dictionaries-and-references) | [Heterogeneous arrays, keys, nulls, identities, truncation and limits](../tests/specification/object_tests.blood) | [Two entries and a numeric array](../tests/verification/object_model_tests.blood) | [216 calls](../tests/verification/README.md#object-refinement) |
| 7.3.8 [Streams](#bounded-streams) | [Two files, binary data, offsets and malformed framing](../tests/specification/stream_tests.blood) | Encoded extent and decoded budget | [576 complete calls](../tests/verification/README.md#stream-refinement) |
| 7.3.4–10, 7.5.4 [Indexed objects](indexed-objects.md) | [Decoded trees, aliases and bounded streams](../tests/specification/loader_tests.blood) | [Length sources and markers](../tests/verification/loader_model_tests.blood) | [160 calls](../tests/verification/README.md#indexed-stream-refinement) |
| 7.3.9–10, 7.5.4 [Indirect objects](#indirect-objects) | [Identity, spans, undefined references, cycles and limits](../tests/specification/resolver_tests.blood) | [Indexed lookup](../tests/verification/resolver_tests.blood) | [480 numeric lookups](../tests/verification/README.md#resolver-refinement) |
| 7.3.8, 7.4.1 [Filter chains](#filter-chains) | [Order, parameters, errors and limits](../tests/specification/filter_chain_tests.blood) | [Nine declarations](../tests/verification/filter_chain_model_tests.blood) | [270 complete calls](../tests/verification/README.md#filter-chain-refinement) |
| 7.4.4.4 [PNG prediction](#png-prediction) | [Xref rows, selectors, geometry and budgets](../tests/specification/png_tests.blood) | [Two rows, six selectors and two caps](../tests/verification/png_model_tests.blood) | [768 complete calls](../tests/verification/README.md#png-refinement) |
| 7.4.3 [ASCII85Decode](#ascii85decode) | [Groups, budgets, markers, exhaustive pairs and composition](../tests/specification/ascii85_tests.blood) | [Single groups](../tests/verification/ascii85_tests.blood) | [2,425 bounded calls](../tests/verification/ascii85_refinement_tests.blood) |
| 7.4.4 FlateDecode | Exact limit, checksum failure, [all one-byte replacements and limits 0–64](../tests/fuzz/exhaustive.py) on one stream | Abstract output bursts only | [Four short zlib members](../tests/verification/stream_refinement_tests.blood), no DEFLATE proof |
| 7.5.6 [Updates to paired and hybrid indexes](document.md#saved-indexes-and-reserved-numbers) | [Revised streams, generations and budgets](../tests/specification/saved_index_tests.blood) | [Three bases, two changes and three budgets](../tests/verification/document_model_tests.blood) | [18 loads](../tests/verification/README.md#document-refinement). Reserved slots, stale parameters and alternate hint bounds have concrete and mutation tests. |
| F.3.3–4, F.3.11 [Linearized classic tables](document.md#linearized-classic-tables) | [Two tables, hint extent, page identity and optional first-row spelling](../tests/specification/linearized_tests.blood) | [Split ranges, row budget, exact offsets and identity](../tests/verification/document_model_tests.blood) | [48 loads](../tests/verification/README.md#document-refinement). [Null trailer entries before and after a save](../tests/specification/saved_index_tests.blood) use concrete tests outside the model. |
| F.3.1, F.3.4, F.3.6, F.3.11 [Linearized streams](document.md#linearized-streams) | [Self entries, budgets, packed slots, hints and trailer agreement](../tests/specification/linearized_tests.blood) | [Paired unfiltered sections, heads, budgets and self entries](../tests/verification/document_model_tests.blood) | [72 loads](../tests/verification/README.md#document-refinement). Packed slots and repeated metadata have concrete tests. |
| 7.5.2–6 [Classic documents](document.md) | [Headers, trailers, updates, identity and limits](../tests/specification/document_tests.blood) | [Newest rows across two revisions](../tests/verification/document_model_tests.blood) | [105 complete loads](../tests/verification/README.md#document-refinement) |
| 7.5.4–5, 7.5.8 [Stream-indexed documents](document.md#cross-reference-streams) | [Flate, identity, updates and limits](../tests/specification/document_stream_tests.blood), [compact free head through page text](../tests/specification/compact_reader_tests.blood) | [Version, budgets, free links across updates, self-entry and root](../tests/verification/document_stream_model_tests.blood) | [1,536 single sections and 72 linked histories](../tests/verification/README.md#document-refinement) |
| 7.5.6–8 [Gaps in incremental streams](document.md#saved-indexes-and-reserved-numbers) | [Two saves](../tests/specification/saved_stream_tests.blood) and [owner checks](../tests/specification/saved_stream_guard_tests.blood) | [Gap width, opt-in, root, reuse, head and budget](../tests/verification/document_model_tests.blood) | [20 document loads](../tests/verification/README.md#document-refinement). Compressed owners and [row mutations](../tests/fuzz/saved_stream_tests.blood) have separate concrete checks. |
| 7.5.8 [Omitted stream row](document.md#saved-indexes-and-reserved-numbers) | [Single and revised files](../tests/specification/omitted_xref_tests.blood) and [row mutations](../tests/fuzz/research_tests.blood) | [Owner, generation, address, head, gap, root and row budget](../tests/verification/document_model_tests.blood) | [32 calls with two widths](../tests/verification/README.md#document-refinement). Incremental inheritance has concrete coverage only. |
| 8.6.8, 9.4.3, 14.6.3 [RGB adjustment cells](page-text.md#adjustment-only-clipping-and-large-figures) | [Saved Form with gray and RGB cells](../tests/specification/rgb_clip_tests.blood) | The marked-content model omits colour operands and nested Form execution | [Compare with strict saves outside the mark](../tests/fuzz/saved_stream_tests.blood) and check [invalid components and show shapes](../tests/specification/saved_stream_guard_tests.blood). No proof of this combined sequence. |
| 7.3.7, 8.10, 9.4.3, 14.6 [Form resources and marked cells](page-text.md#adjustment-only-clipping-and-large-figures) | [Direct maps, nesting and balance](../tests/specification/research_content_tests.blood) | Existing marked and invocation models exclude oversized maps and these operator sequences | [Equivalent save placement](../tests/fuzz/research_tests.blood), boundary cases and browser extraction. No proof of arbitrary resource dictionaries. |
| 9.3.6, 9.4.1–3 [Inherited clipping mode](#whole-document-text-compatibility) | [Strict and document readers, Forms and rejected resets](../tests/specification/inherited_clip_tests.blood) | The page model sets the second mode before `BT`. It omits a reset inside the second text object. | 128 concrete mode and policy combinations, [equivalent strict streams](../tests/fuzz/inherited_clip_tests.blood) and [pypdf operands](../tests/differential/reference.py). No refinement proof for reset timing. |
| 9.4.4, 9.6.6.2, 9.9, 9.10.2 [Reencoded Type1C glyphs](page-text.md#reencoded-type1c-glyphs) | [Ligatures, degree and bars](../tests/specification/reencoded_cff_tests.blood) and [MathTime](../tests/specification/mathtime_cff_tests.blood) | The assembly model covers native double bars. Private font identities, reencoding and scaled geometry are outside it. | [64 evidence and budget cases, replacement boundaries](../tests/specification/cff_evidence_tests.blood), [generated reencodings](../tests/fuzz/reencoded_cff_tests.blood) and [FontTools](../tests/differential/reference.py). No refinement proof for these private names. |
| 9.6.6.2, 9.10.2 [Embedded math symbols](page-text.md#embedded-math-symbols) | [WASY, C3 and CMEX10](../tests/specification/research_glyph_tests.blood) | Font identity and outline meaning are outside the text model | Positive and conflicting program cases check source spans, slot identity and precedence. No proof of font semantics. |
| 7.5.8.4 [Hybrid indexes](document.md#hybrid-indexes) | [Empty update, visible rows, hidden member and budgets](../tests/specification/hybrid_tests.blood) | [Retired placeholders, repeated addresses, owner and slot](../tests/verification/document_model_tests.blood) | [103 loads, including null and omitted Info](../tests/verification/README.md#document-refinement). Physical framing, encryption and member identity have concrete tests. |
| 7.5.7–8 [Object streams](object-streams.md) | [Type 2 lookups, typed values, spans and limits](../tests/specification/object_stream_tests.blood) | [Two members with a separator](../tests/verification/object_stream_model_tests.blood) | [960 selections including leading space](../tests/verification/README.md#object-stream-refinement) |
| 7.5.6–8 [Compressed lookup](indexed-objects.md#compressed-members) | [Catalog to page bytes](../tests/specification/packed_tests.blood), [owner and length errors](../tests/specification/packed_resolver_tests.blood), [number reuse](document.md#reusing-object-numbers) | [Current rows and free-list history](../tests/verification/packed_model_tests.blood) | [120 document and member reads](../tests/verification/README.md#compressed-lookup-refinement). The [64 three-owner collection graphs](../tests/fuzz/collection_tests.blood) are checked separately with direct or shared indirect lengths and a defined or undefined null terminator. |
| 7.5.4–5, 7.5.8 [Cross-reference streams](xref-streams.md) and [compact head compatibility](xref-streams.md#compact-object-zero) | [Sparse sections, defaults, locations, bounds and resolver bridge](../tests/specification/xref_stream_tests.blood) | [Two-row sections and object zero](../tests/verification/xref_stream_model_tests.blood) | [832 complete reads](../tests/verification/README.md#cross-reference-stream-refinement) |
| 9.7.4–5, 9.9, 9.10.2–3 [Document font evidence](#document-font-evidence) | [Embedded character tables](../tests/specification/document_font_evidence_tests.blood), [matching glyphs](../tests/specification/composite_math_tests.blood) and [marks](../tests/specification/document_mark_tests.blood) | Font outlines and author intent are outside the page model | [Program and scope mutations](../tests/specification/document_extension_tests.blood), no proof of glyph identity |
| 7.4.4 [Document trailer recovery](page-text.md#flate-recovery-for-document-text) | [Cut Adler-32 prefix, CMap, limits and mutations](../tests/specification/flate_eol_tests.blood) | Damaged zlib input is outside the model | No implementation proof for recovery. Independent zlib and bounded parser checks cover the examples. |
| 8.5.4, 9.4.2–3 [Display order and clipping](page-text.md#document-reading-order) | [Headers, scripts, labels and clipped copies](../tests/specification/document_lines_tests.blood) | No finite model of intended reading order | [Generated source and geometry checks](../tests/fuzz/document_order_tests.blood). The page-text refinement excludes display heuristics. |
| 7.3.8.1–2, 7.4.4.1 [Local Flate LF exception](file-reader.md#counted-flate-line-endings) | [Page, Form and ToUnicode cases](../tests/specification/flate_eol_tests.blood) | [Member tails, opt-ins, checksums and encoded budget](../tests/verification/flate_lf_model_tests.blood) | [576 page reads](../tests/verification/README.md#flate-lf-refinement) |
| 7.3.8, 7.4.4, 7.5, 7.7–8 [File to page](file-reader.md) | [Order, provenance and limits](../tests/specification/reader_tests.blood), [counted Flate EOL compatibility](../tests/specification/flate_eol_tests.blood) | [Two pages and Flate boundaries](../tests/verification/reader_model_tests.blood) | [144 page selections and 192 Flate cases](../tests/verification/README.md#file-reader-refinement) |
| 7.7.2–3 [Catalog and page dictionaries](page-tree.md#from-a-catalog) | [Parsed values, identity, inheritance and limits](../tests/specification/page_objects_tests.blood) | [One page, two streams and six faults](../tests/verification/page_objects_model_tests.blood) | [144 parsed walks](../tests/verification/README.md#catalog-refinement) |
| 7.7.2–3 [Page tree](page-tree.md) | [Ordered traversal, inherited attributes, contents and malformed graphs](../tests/specification/page_tree_tests.blood) | [Two leaves, branch overrides and defects](../tests/verification/page_tree_model_tests.blood) | [256 complete walks](../tests/verification/README.md#page-tree-refinement) |
| 7.5.4–6 [Classic cross-reference sections](#classic-cross-reference-sections) | [Tables, tails, revisions, limits and errors](../tests/specification/xref_tests.blood) | [One-row sections](../tests/verification/xref_model_tests.blood) | [1,800 supplied-offset reads](../tests/verification/xref_refinement_tests.blood) |
| 7.8.3, 8.8–10 [Named XObjects](xobjects.md) | [Page scopes, metadata, spans and limits](../tests/specification/xobject_tests.blood) | [Two scopes with seven binding cases](../tests/verification/xobject_model_tests.blood) | [84 descriptor and repeated binding cases](../tests/verification/README.md#named-xobject-refinement), [alias and scope limits](../tests/specification/page_bindings_tests.blood) |
| 8.9.2, 8.9.6–7 [Inline image masks](page-text.md#inline-image-masks) | [Unfiltered rows, Group 4 framing, singleton arrays, explicit defaults, null parameters, zero filters, Indexed references, named devices, direct and resource device arrays, string palettes and scope](../tests/specification/inline_image_tests.blood) | [Three widths, two rows and five byte counts](../tests/verification/page_text_model_tests.blood) | [30 unfiltered actions across both APIs, each with four Decode spellings](../tests/verification/README.md#page-text-refinement). Encoded framing and escaped filter names have [alignment and spelling tests](../tests/fuzz/inline_image_tests.blood). |
| 7.8.3, 8.2, 8.8–10 [Execute Do](page-text.md#executing-do) | [Image, repeated forms, scopes, cycles and limits](../tests/specification/invocation_tests.blood) | [Seven targets, call budgets and marked forms](../tests/verification/invocation_model_tests.blood) | [74 full selections](../tests/verification/README.md#form-invocation-refinement) |
| 7.8.2, 9.3–4 [Text instructions](#text-instructions) | [Greeting, mixed array, rejection and EOF](../tests/specification/instruction_tests.blood) | Six operator spellings, ordering, text scope | [Typed steps and EOF](../tests/verification/README.md#instruction-refinement) |
| 7.8.2, 8.2–4, 9.3–4 [Extended instructions](#text-instructions) | [Transformations, graphics and text state, positioning and quotes](../tests/specification/extended_instruction_tests.blood) | [Two saves and selected operand prefixes](../tests/verification/graphics_model_tests.blood) | [Typed model steps, output and EOF](../tests/verification/README.md#graphics-refinement). Other parameters and deeper stacks have concrete tests only. |
| 8.2, 8.7.4.2, 14.6.3 [Shading paint](#shading-paint) | [Name and scope](../tests/specification/extended_pipeline_tests.blood), [Form calls](../tests/specification/invocation_tests.blood) and [clip membership](../tests/specification/marked_clip_tests.blood) | [Graphics state and pending operands](../tests/verification/graphics_model_tests.blood), [visibility in all eight text modes](../tests/verification/page_text_model_tests.blood) | [Typed transitions](../tests/verification/README.md#graphics-refinement) and [16 page reads](../tests/verification/README.md#page-text-refinement) |
| 8.4.5 [Named graphics state](#named-graphics-state) | [Escaped name, font invalidation and restoration](../tests/specification/extended_pipeline_tests.blood) | [One name in either scope, two saves](../tests/verification/graphics_model_tests.blood) | [Typed assembler steps](../tests/verification/README.md#graphics-refinement). Decoded names have concrete and fuzz coverage. |
| 8.2, 8.5, 8.6.8 [Paths](#path-instructions) | [Construction and painting](../tests/specification/path_tests.blood), [opt-in recovery](../tests/specification/marked_clip_tests.blood) | [Placement, device colours and both recovery settings](../tests/verification/path_model_tests.blood) | [State, spans, output and EOF](../tests/verification/README.md#path-refinement) |
| 8.6.4, 8.6.8 [Device colours](#device-colours) | [Stroke, fill, ranges and errors](../tests/specification/device_colour_tests.blood) | [Six signatures in both scopes](../tests/verification/graphics_model_tests.blood) | [Operator, spans and state](../tests/verification/README.md#graphics-refinement). Numeric ranges have concrete and generated tests. |
| 8.4.2, 8.6.8 Table 74 [Colour spaces](#colour-spaces) | [Decoded names, components, patterns and text](../tests/specification/colour_space_pipeline_tests.blood) | [Independent fill and stroke spaces, one save and both scopes](../tests/verification/colour_space_model_tests.blood) | [Typed instruction sequences, errors and EOF](../tests/verification/README.md#colour-space-refinement). Resource definitions and rendering are outside this proof. |
| 9.7.6.2, 9.10.2–3 [ToUnicode CMaps](#tounicode-cmaps) | [Decoded streams and code lookups](../tests/specification/tounicode_tests.blood) | [Two widths, 43 forms](../tests/verification/tounicode_tests.blood) | [2,412 complete calls](../tests/verification/README.md#tounicode-refinement) |
| 7.3.8, 7.4.4, 7.8.3, 9.3.1, 9.10.2–3 [Page fonts](page-fonts.md) | [Inherited resources, embedded maps and optional width repair](../tests/specification/page_fonts_tests.blood), [counted Flate separators](../tests/specification/flate_eol_tests.blood) | [Contexts, widths and Flate boundaries](../tests/verification/font_model_tests.blood) | [384 transactions](../tests/verification/README.md#page-font-refinement) |
| 8.4, 9.3–4, 9.6, 9.7.5.2 [Text runs](text-runs.md) | [Typed shows, font state, budgets and extraction](../tests/specification/run_tests.blood) | [Simple and Identity-H selections, including split strings](../tests/verification/run_model_tests.blood) | [324 page calls](../tests/verification/README.md#text-run-refinement) |
| 9.4.3, 9.10.2 [Unicode extraction](#unicode-extraction) | [Font switches, code ranges, missing maps and limits](../tests/specification/extraction_tests.blood) | [Two pieces, nine symbols](../tests/verification/extraction_model_tests.blood) | [405 calls](../tests/verification/README.md#extraction-refinement) |
| 9.6.6, 9.10.2, D.2 [WinAnsi](winansi.md) | [Price, map priority and unsupported fonts](../tests/specification/winansi_tests.blood) | [One byte](../tests/verification/winansi_model_tests.blood) | [All 256 codes](../tests/verification/README.md#winansi-refinement) |
| 9.6.6.2, 9.9, 9.10.2–3 [Embedded program gaps](#embedded-program-gaps) | [Type 1 and Type1C slots, source links and byte charges](../tests/specification/program_gap_tests.blood) | [Two fonts sharing a budget](../tests/verification/page_text_model_tests.blood) | [48 calls and two deliberate faults](../tests/verification/README.md#page-text-refinement) |
| 9.10.2–3 [Simple-font ToUnicode gaps](#simple-font-tounicode-gaps) | [Declared sequences, explicit overrides, bounds and source links](../tests/specification/page_text_tests.blood) | [Priority and codespace invariants](../tests/verification/page_text_model_tests.blood) | [27 selections and strict-mode controls](../tests/verification/README.md#page-text-refinement) |
| 7.3.9, 7.8.3, 9.3–4, 9.6, 9.8, 9.10 [Page text](page-text.md) | [Inherited fonts, mixed encodings and budgets](../tests/specification/page_text_tests.blood) | [Nine resource environments](../tests/verification/page_text_model_tests.blood) | [81 full selections](../tests/verification/README.md#page-text-refinement) |
| 9.6.2.2, 9.6.6, D.5–6 [Standard symbolic Type 1](#standard-symbolic-type-1-fonts) | [Face selection](../tests/specification/standard_symbolic_tests.blood) and [all 512 slots](../tests/specification/standard_symbolic_table_tests.blood) | [Five resource cases](../tests/verification/page_text_model_tests.blood) | [120 additional calls](../tests/verification/README.md#page-text-refinement) |
| 9.6.2.2, 9.6.6.2, D.2 [Standard Latin Type 1](page-text.md#standard-latin-type-1-fonts) | [Exact names, null descriptors, quotes and exclusions](../tests/specification/standard_type1_tests.blood) | [Strict and enabled cases](../tests/verification/page_text_model_tests.blood) | [80 calls through both readers](../tests/verification/README.md#page-text-refinement) |
| 7.3.5, 7.3.10, 9.6.4, 9.8.1 [Indirect font names](page-text.md#indirect-font-names) | [Shared names, alias limits and program selection](../tests/specification/font_names_tests.blood) | [Nine name cases](../tests/verification/page_text_model_tests.blood) | [18 selections across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.8.1–2 [Missing descriptor Type](page-text.md#missing-descriptor-type) | [Opt-in, explicit assignments and invalid fields](../tests/specification/page_text_tests.blood) | [Six descriptor cases in both modes](../tests/verification/page_text_model_tests.blood) | [96 direct and indirect selections](../tests/verification/README.md#page-text-refinement) |
| 7.8.3, 8.4.5 [Named graphics state on pages](page-text.md#selecting-a-mapping) | [Indirect states, uncertainty and limits](../tests/specification/extgstate_tests.blood) | [Four states with optional selection and save](../tests/verification/page_text_model_tests.blood) | [32 whole-page calls across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.9, 9.10.2 [Type1C PSTricks](#type1c-pstricks) | [Dual slot check](../tests/specification/cff_tests.blood) | [Matching and misplaced slots](../tests/verification/page_text_model_tests.blood) | [16 calls](../tests/verification/README.md#page-text-refinement) |
| 9.6.6, 9.7, 9.10 [Font recovery examples](#font-recovery-examples) | [CNS1 and CFF cases](../tests/specification/font_recovery_tests.blood) | External mappings and private conventions outside the model | [Direct checks and negative cases](#font-recovery-examples) |
| 9.6.4, 9.6.6.2, 9.9 [Type1C subset](#type1c-subset) | [Original name and custom encoding](../tests/specification/cff_tests.blood) | [Matching and conflicting names](../tests/verification/page_text_model_tests.blood) | [32 reads across both page APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6, 9.9, 9.10.2 [BookMaster pointer](#bookmaster-pointer) | [Named override, charset and precedence](../tests/specification/cff_tests.blood) | [Matching and foreign fonts](../tests/verification/page_text_model_tests.blood) | [32 reads across both page APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.9, 9.10.2, D.6 [Type1C symbols](#type1c-symbols) | [Identity, slots and supplements](../tests/specification/cff_tests.blood) | [Two faces and version mismatches](../tests/verification/page_text_model_tests.blood) | [48 reads across both page APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6, 9.9, 9.10.2 [Type1C](page-text.md#type1c) | [Encoding, charset, limits and precedence](../tests/specification/cff_tests.blood) | [Compact font cases](../tests/verification/page_text_model_tests.blood) | [Page and document reads](../tests/verification/README.md#page-text-refinement) |
| 9.3.2–4, 9.3.7, 9.4.3–4 [LASY low lines](page-text.md#assembled-tex-symbols) | [Quote placement, spacing and overlap](../tests/specification/document_mark_tests.blood) | The assembly model omits continuous positioning and font metrics. | [Generated equivalent shows and spacing controls](../tests/fuzz/lasy_geometry_tests.blood), pypdf operand checks and installed-wheel tests. No proof of glyph positioning. |
| 9.6.6.2, 9.8.1–2, 9.9, 9.10.2 [TeX program identities](page-text.md#tex-manual-and-mathematical-symbols) | [manfnt, wasy10 and LASY](../tests/specification/tex_face_tests.blood) | [Four font environments](../tests/verification/page_text_model_tests.blood) | [42 page reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2, D.6 [Dingbats](page-text.md#dingbats) | [Exact face and slots](../tests/specification/dingbat_tests.blood) | [Two program identities](../tests/verification/page_text_model_tests.blood) | [18 program reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.9, 9.10.2 [Embedded Type 1](page-text.md#embedded-type-1-programs) | [Named slots, bounds and malformed programs](../tests/specification/type1_program_tests.blood) | [Four program environments](../tests/verification/page_text_model_tests.blood) | [36 program reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.4, 9.6.6.2, 9.8, 9.9, 9.10.2–3 [LaTeX picture symbols](#latex-picture-symbols) | [Four 256-byte domains and metadata controls](../tests/specification/picture_tests.blood) | [Six font environments](../tests/verification/page_text_model_tests.blood) | [54 page calls](../tests/verification/README.md#page-text-refinement) |
| 7.3.10, 7.4.4, 9.6.6.2, 9.8.1, 9.9, 9.10.2, D.2 [Type 1 declarations and TeX symbols](#type-1-fontfile-declarations) | [Framing, names and disputed slots](../tests/specification/pfa_tests.blood) | [Nine additional environments](../tests/verification/page_text_model_tests.blood) | [81 page calls](../tests/verification/README.md#page-text-refinement) |
| 9.6.3, 9.6.6.4, 9.10.2, D.2 [TrueType MacRoman](page-text.md#truetype-macroman) | [Named encoding, explicit overrides and indirect descriptor](../tests/specification/macroman_tests.blood) | [Four codes at two capacities](../tests/verification/page_text_model_tests.blood) | [32 selections across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6, 9.10.2, D.2 [Type 1 MacRoman](page-text.md#type-1-macroman) | [Names, bases, evidence, limits and sources](../tests/specification/macroman_tests.blood), [all 256 codes](../tests/specification/macroman.py) | [Six font environments and four bytes](../tests/verification/page_text_model_tests.blood) | [96 page selections across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.5, 9.6.6.2, 9.7.4.2, 9.10.2 [Document font marks](#document-font-marks) | [Three synthetic fonts](../tests/specification/font_marks_tests.blood) | Drawing identity is outside the page model. | [FontTools and pypdf](../tests/differential/reference.py), [truncations and controls](../tests/specification/font_marks_boundary_tests.blood). No implementation proof. |
| 9.6.5, 9.6.6.3, 9.10.2, 14.9.4 [Type 3 document evidence](#type-3-document-evidence) | [Named gap, vector drawing and mask](../tests/specification/type3_evidence_tests.blood) | [Existing page model](../tests/verification/README.md#page-text-refinement) covers strict precedence. Document glyph identity is outside that model. | [Independent drawing generation](../tests/differential/type3_outlines.py), [mutations and limits](../tests/specification/type3_boundary_tests.blood). No document refinement proof. |
| 9.6.5, 9.6.6.3, 9.10.2 [Type 3 Differences](page-text.md#type-3-differences) | [Explicit names, numeric misses, indirect entries and errors](../tests/specification/differences_tests.blood) | [Named, unknown and absent codes with and without ToUnicode](../tests/verification/page_text_model_tests.blood) | [32 page reads across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.5, 9.6.6.3, 9.10.2, 14.9.4 [EC Typewriter](page-text.md#ec-typewriter) | [Full subset, gaps, limits and priority](../tests/specification/cork_tests.blood) | [Six environments and a changed sibling](../tests/verification/page_text_model_tests.blood) | [48 single-code reads across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.5, 9.6.6.3, 9.10.2 [pdfTeX TS1](page-text.md#pdftex-ts1) | [Exact masks, gaps, conflicts, budgets and priority](../tests/specification/ts1_tests.blood) | [Six environments and a one-bit fault](../tests/verification/page_text_model_tests.blood) | [48 single-byte reads across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.5, 9.6.6.3, 9.10.2 [PSTricks bullet](page-text.md#pstricks-bullet) | [Alias, conflicting metrics and limits](../tests/specification/differences_tests.blood) | [Seven font environments and both option settings](../tests/verification/page_text_model_tests.blood) | [56 page selections across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.6.6, 9.10.2, D.2 [Type 1 Differences](page-text.md#type-1-differences) | [Overrides, bases, source links, scope and limits](../tests/specification/differences_tests.blood) | [Six encoding cases and twenty-two code queries](../tests/verification/page_text_model_tests.blood) | [528 selections across both APIs](../tests/verification/README.md#page-text-refinement) |
| 9.4.3–4, 9.10.2 [Assembled TeX symbols](#assembled-tex-symbols) | [Exact parts, position and limits](../tests/specification/document_gap_tests.blood) | [Six constructions and two placements](../tests/verification/page_text_model_tests.blood) | [24 document and tagged calls](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2 [TeX math slots](#tex-math-slots) | [Embedded slots](../tests/specification/type1_program_tests.blood), [gaps](../tests/specification/program_gap_tests.blood) and [six pairs](../tests/specification/adobe_glyph_tests.blood) | [Vertical arrows and mathematical dotless j](../tests/verification/page_text_model_tests.blood) | [72 of the Differences reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2 [TeX relations and marks](#tex-relations-and-marks) | [Program and source spans](../tests/specification/type1_program_tests.blood), [52 pairs](../tests/specification/adobe_glyph_tests.blood) | [Congruence, mapsto stub, turnstile and tie](../tests/verification/page_text_model_tests.blood) | [96 of the Differences reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2 [CMEX delimiter components](#cmex-delimiter-components) | [Embedded pieces](../tests/specification/type1_program_tests.blood) and [all 19 names](../tests/specification/adobe_glyph_tests.blood) | [Left upper hook and extension](../tests/verification/page_text_model_tests.blood) | [48 of the Differences reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2 [CMEX math names](#cmex-math-names) | [Embedded slots](../tests/specification/type1_program_tests.blood) and [all 94 names](../tests/specification/adobe_glyph_tests.blood) | [N-ary union and right parenthesis](../tests/verification/page_text_model_tests.blood) | [48 of the Differences reads](../tests/verification/README.md#page-text-refinement) |
| 9.6.6.2, 9.10.2 [TeX and Unicode glyph names](#tex-and-unicode-glyph-names) | [Program declarations](../tests/specification/type1_program_tests.blood) and [production names](../tests/specification/differences_tests.blood) | [Visible space, multi-scalar miss and uniFB01](../tests/verification/page_text_model_tests.blood) | [Page refinement](../tests/verification/README.md#page-text-refinement) and [204 TeX assignments](../tests/specification/adobe_glyph_tests.blood) |
| 9.6.6, 9.10.2 [Adobe glyph sequences](#adobe-glyph-sequences) | [Differences](../tests/specification/differences_tests.blood) and [Type1C](../tests/specification/cff_tests.blood) | [Five sources, sequence option and scalar limits](../tests/verification/page_text_model_tests.blood) | [Both page APIs](../tests/verification/README.md#page-text-refinement) |
| 9.10.2 [Adobe glyph names](#adobe-glyph-names) | [Suffixes, exclusions and source spans](../tests/specification/differences_tests.blood) | [One suffixed assignment in the Differences relation](../tests/verification/page_text_model_tests.blood) | [Page refinement](../tests/verification/README.md#page-text-refinement) and [exhaustive table test](../tests/specification/adobe_glyph_tests.blood) |
| 9.7.3–6, 9.10.2 [Adobe CID maps](page-text.md#adobe-cid-maps) | [GB1, Japan1, Identity and RKSJ boundaries and misses](../tests/specification/adobe_cid_tests.blood), [CNS1](../tests/specification/font_recovery_tests.blood) and [Korea1](../tests/specification/frontier_fonts_tests.blood) | [Fourteen selections with two policies and three scalar limits](../tests/verification/page_text_model_tests.blood) | [84 tagged reads](../tests/verification/README.md#page-text-refinement) |
| 7.9.2.2, 9.7.5.2, 14.9.4, D.3 [Tagged page text](page-text.md#tagged-page-text) | [Identity-H, replacement scopes and source records](../tests/specification/tagged_page_text_tests.blood) | [Six marked cases with one or two shows](../tests/verification/page_text_model_tests.blood) | [36 additional selections](../tests/verification/README.md#page-text-refinement) |
| 7.8.3, 14.6.2, 14.9.4 [Named properties](page-text.md#tagged-page-text) | [Inherited, form-local, indirect and packed lists](../tests/specification/named_properties_tests.blood) | [Ordinary, replacing and absent bindings](../tests/verification/page_text_model_tests.blood) | [18 additional selections](../tests/verification/README.md#page-text-refinement) |
| 14.6.3 [Marked clipping](page-text.md#tagged-page-text) | [Nested marks, paths, rendering modes and replacement coverage](../tests/specification/marked_clip_tests.blood) | [Two text objects and five showing operands in all eight rendering modes](../tests/verification/page_text_model_tests.blood) | [128 pairs and 80 checks for glyph presence](../tests/verification/README.md#page-text-refinement) |
| 9.3.6, 14.6.3 [Type 3 rendering](page-text.md#tagged-page-text) | [Painted glyphs, saved fonts, aliases and coverage](../tests/specification/type3_marked_tests.blood) | [Type 3 followed by Type 1 in all mode pairs](../tests/verification/page_text_model_tests.blood) | [128 additional selections](../tests/verification/README.md#page-text-refinement) |
| 14.8.2.3.3 [Reverse-order show strings](page-text.md#tagged-page-text) | [Simple and Identity-H strings, replacements and ranges](../tests/specification/reversed_tests.blood) | [Two string boundaries, two show forms and five scalar limits](../tests/verification/page_text_model_tests.blood) | [20 additional selections](../tests/verification/README.md#page-text-refinement) |
| 7.8.2 [Compatibility sections](#compatibility-sections) | [Nested sections, text, errors and forms](../tests/specification/compatibility_tests.blood) | [All 33 depths inside and outside text](../tests/verification/compatibility_model_tests.blood) | [133 states and 727 transitions](../tests/verification/README.md#compatibility-refinement) |
| 14.6, 14.9.4 [Marked content](#marked-content) | [Nested scopes, property lists, replacement bytes and rejection](../tests/specification/marked_tests.blood), [paths and colours](../tests/specification/marked_graphics_tests.blood) | [Point events, two nested sequences and text scope](../tests/verification/marked_model_tests.blood) | [19 states and 100 transitions](../tests/verification/README.md#marked-content-refinement) |
| 7.2, 7.8.2 Reader control | Recovery policy belongs to Visceral | Finite progress graph | Pending |

The [model notes](../tests/verification/README.md) define the exact domains, limitations and witnesses. Composite font segmentation requires an explicitly bound Identity-H, Identity-V, 90ms-RKSJ-H or 90pv-RKSJ-H encoding. Rendering remains outside this suite.

## Byte classification

The [lexer](../src/byte_class.blood) accepts one unsigned byte at a time. Exactly one predicate is true.

| Predicate | Bytes | Count |
| --- | --- | ---: |
| `is_whitespace` | NUL, tab, LF, form feed, CR, space | 6 |
| `is_delimiter` | `( ) < > [ ] { } / %` | 10 |
| `is_regular` | All others, including vertical tab and bytes 0x80–0xff | 240 |

Context determines what the byte means. For example, `%` starts a comment in outer syntax and is data inside `(50%)`. The predicates classify the byte alone.

## Plain tokens

The [plain scanner](../src/plain.blood) accepts a restricted grammar for uncompressed content that has already been located. It emits one mark per input byte. The marks preserve source ranges without copying or interpreting values.

| Mark | Meaning |
| --- | --- |
| `w` | Start of an ASCII letter sequence, such as `BT`. No operator lookup occurs. |
| `n` | Slash starting a name containing zero or more ASCII letters or digits. |
| `i` | Start of an unsigned sequence of decimal digits. No integer conversion or range check occurs. |
| `s` | Opening parenthesis of a literal string containing printable ASCII except parentheses and backslash. |
| `+` | Continuation of a token, including spaces in strings and the closing parenthesis. |
| Space | One of the six PDF whitespace bytes outside a string. |

An opening parenthesis or slash can follow another token without whitespace. A closing parenthesis ends the string immediately.
Mixed regular runs like `1a`, comments, escapes, nesting, arrays, signed numbers and decimals are outside this grammar.
`scan_plain` returns false on unsupported input, an unterminated string or a short output buffer. Discard all marks on failure.
Rejection here makes no claim about validity under the full PDF standard.

The [finite proof](../tests/verification/README.md#plain-token-refinement) checks each byte transition and EOF decision.
The [mutation test](../tests/fuzz/plain_tests.blood) also exercises truncation, output bounds and untouched guard bytes.

## Token boundaries and comments

Call [`visceral.lexer.next_boundary(input, mut at)`](../src/boundaries.blood) at an outer syntax boundary in a decoded content stream. Start at zero. Each successful call advances to the exclusive end of a nonempty range in the original input. A `Word` spans consecutive regular bytes. A `Delimiter` spans one byte. For `BT/F1` the ranges are `BT [0,2)`, `/ [2,3)` and `F1 [3,5)`. The [content tokenizer](#content-tokens) uses these boundaries to recognize names and paired delimiters.

The scanner skips the six whitespace bytes and comments. In `q%ignore this\rQ`, the percent sign ends `q` and starts a comment. The CR ends it. The two words occupy `[0,1)` and `[14,15)`. LF and CRLF also separate the words. At EOF a final word is returned once and an unfinished comment is discarded. Empty input and repeated calls at EOF return `.None` with the cursor at the input length. The slice end is final, even for a truncated slice.

The caller must take over after an opening parenthesis and resume after the matching close. Otherwise an outer scan would treat the percent sign in `(50% off)` as a comment. Do not run this scanner over arbitrary file, image, stream or string data. It does not validate objects, decode literals or interpret operators.

The three new [synthetic fragments](../tests/specification/content.json) (`comment-touching-word`, `comment-at-eof` and `two-percent-signs`) were written for Visceral and may be redistributed with the project. [The Play example](../examples/boundaries.blood) records the real scanner ranges for the last fragment, decodes the literal and resumes scanning at the returned offset. It runs independently of [the playground](../playground/README.md).

To check playback offline with Chrome installed, run `make boundary-demo` and then `uv run --no-project --with playwright==1.66.1 python examples/test_boundaries.py`. The browser check is separate from CI.

## Literal strings

Pass the opening parenthesis offset to [`visceral.literals.read(input, start, mut output)`](../src/literal.blood).
When [the scanner](#token-boundaries-and-comments) returns `(`, use the delimiter’s `start`. On success,
`output[0..written]` contains the raw decoded bytes. Resume at `end`, the exclusive absolute source offset.
In `BT(a(b)c)Tj` the call at 2 writes `a(b)c` and returns 9, the position of `T`. No font decoding occurs.

Unescaped inner parentheses balance and remain data. Backslash quotes parentheses and backslash,
maps `\n \r \t \b \f` according to Table 3 and otherwise leaves an unknown escaped byte unchanged.
An octal escape consumes one to three digits and keeps the low eight bits. Thus `\7778` gives `ff 38`.
CR, LF and CRLF each become one LF, or disappear after a backslash.

| Failure | First condition encountered |
| --- | --- |
| `Malformed` | The offset is outside the slice or the byte there is not `(`. No trivia is skipped. |
| `Unfinished` | The input ends before the matching close, including during an escape. |
| `OutputTooSmall` | The next decoded byte would exceed the supplied buffer. |

Discard the result on failure. The reader clears any prefix it wrote. It uses a single pass and constant
extra space. The nesting counter is a `u64`, so a single input slice cannot overflow it. The
[finite model](../tests/verification/README.md#literal-refinement) sets a separate depth limit of three.

For fragmented input, initialize `visceral.literals.State {}` after consuming the opener.
Call `step(mut state, .Some(b))` for each additional byte, appending `prefix` then `byte` when present.
A short octal escape followed by an ordinary byte can produce both. Keep the state at a chunk boundary.
Only final EOF uses `.None`. Stop on `Closed` and discard accumulated bytes on `Unfinished` or `TooDeep`.
The [split tests](../tests/specification/literal_tests.blood) and [generated strings](../tests/fuzz/literal_tests.blood)
exercise the caller and buffer contract separately from the step proof.

## Content tokens

Call [`visceral.content.next_token(input, mut at, mut scratch, reader)`](../src/content.blood)
on a complete decoded content stream, starting at zero. The scanner skips outer whitespace and comments.
A token covers `input[start..end]` in the original stream and advances `at` to `end`.
EOF returns `.None` with `at == input.len()`, including after trailing comments and on repeated calls.
A failure leaves the supplied cursor unchanged. `Error.at` identifies the offending opener or word after trivia,
or the supplied cursor if it exceeds the length. Stop on error. A caller may retry with a reader or more space.

| Syntax | Result |
| --- | --- |
| Word starting with an ASCII digit, sign or period | Entire word must pass the [exact number reader](#numeric-objects). Malformed and out-of-range results stay distinct. |
| `true`, `false`, `null` | Boolean or null, case-sensitive |
| `[`, `]`, `<<`, `>>` | Individual opening or closing tokens, without nesting checks |
| `/`, `(`, single `<` | Reader request at the opener for a name, literal or hexadecimal string |
| `)`, single `>`, `{`, `}` | Unexpected delimiter |
| `BI`, `ID`, `EI`, `stream` | Unsupported inline image or stream. Never resume by scanning its payload. |
| Other regular word | Operator candidate with its exact source spelling |

The numeric prefix rule and binary stop policy are local choices. This layer does no operator lookup,
operand assembly, stream extraction, font decoding or recovery. Use `scan_plain` for the restricted race.

**Reader contract.** Implement `visceral.content.Reader` to decode one object from the original input.
The reader owns the syntax and exact extent. The tokenizer checks progress, bounds, closing delimiters
and scratch capacity. Only `Bytes(format, written)` makes `scratch[0..written]` valid. Copy bytes you need
before the next call. Discard scratch on failure, including on a short buffer. An empty value needs no space.
The built-in `Pending {}` returns `Reader(format, Unavailable)`. Pass [`Objects {}`](../src/content_objects.blood) to use the name and string readers.

For `[(A) -120 <42>] TJ` with readers, the tokens are `[ [0,1)`, literal `41 [1,4)`,
integer `-120 [5,9)`, hex string `42 [10,14)`, `] [14,15)` and operator `TJ [16,18)`.
The string values here are decoded bytes in hexadecimal. With `Pending {}` the second call stops at byte 1.

The [token examples](../tests/specification/content_tests.blood) use those same readers in CI.
[Error cases](../tests/specification/content_reader_tests.blood) cover malformed and truncated objects,
byte limits, binary data, impossible results and scratch reuse.

## Content pipeline

ISO 32000-1 §§7.8.2 and 9.4.1–3 put each instruction's operands immediately before its word.
Call [`visceral.pipeline.read_stream(input, at, length, filter, budget, mut scratch)`](../src/pipeline.blood)
at the `stream` keyword with a resolved length, filter and decoded byte budget. The result retains
the [bounded stream](#bounded-streams) with its encoded file range, next file position and decoded
bytes, plus the ordered instructions. A failure distinguishes the stream error from a content error.

For already decoded bytes, call `visceral.pipeline.decoded(input, mut scratch)`. It reads one complete
source, checks each operator and requires a complete state after trailing comments and whitespace.
Only success returns instructions. The lower-level `next_group(input, mut at, mut scratch, max_operands)`
returns the next word candidate and its typed operands before operator validation.

- All ranges are half-open offsets into the decoded bytes. Keep that input for original spellings.
  Names omit the slash in their value. Both string forms carry raw bytes. A text array retains every
  string and exact numeric adjustment, each with its own source range.
- Supply scratch for the largest name, string or complete array payload. The [array reader](#tj-arrays)
  validates from `[` through `]`. The pipeline checks the end and element ranges before committing.
  Each byte object is copied before scratch is reused. The text array adapter needs room for the sum
  of the array's string bytes. The result uses memory proportional to the decoded input.
- Stop on error. A failed group leaves its input cursor unchanged. Syntax errors identify the bad
  token, the array opener for an array failure, or decoded EOF for dangling operands. Operator errors
  carry the word range. An unfinished operator state reports the decoded length. Discard scratch.
  Clean EOF advances to the input length and repeats there. A group at its operand limit
  rejects another array at its opening bracket before decoding it. A stray closing bracket
  always reports an unsupported operand.
- `decoded` and `read_stream` use `TextOnly` with two operand slots and six words (`BT ET Tf Td Tj TJ`).
  For decoded bytes, call `visceral.pipeline.decoded_with_profile(input, .Extended, mut scratch)`
  to enable the [63 supported operators](#content-pipeline-contract) and six slots. Choose once per
  complete source. Both profiles use the same tokenizer, grouping, `instructions.step` and `complete`.
  A seventh number fails at its own offset. A six-number group of the wrong signature fails at the word.
  Unsupported words such as `MP` and `BI` fail explicitly. There is no text
  layout, character mapping, resource lookup, stream concatenation, object or page resolution here.

In the original, redistributable [`pipeline-extended` example](../tests/specification/content.json),
`TextOnly` rejects `q` at [0,1). Extended emits 11 instructions. The six operands of `cm` at [19,21)
include +12 and .75. After selecting font bytes 46 31 (hex), `Tm` at [48,50) sets a text matrix.
The two quote instructions carry bytes 41 and 42. The array [73,85) holds byte 43, adjustment −20
and byte 44. `Q` ends at 92 and the trailing comment takes EOF to 96. The pipeline preserves the
instructions for the caller to apply. It performs no matrix arithmetic.

For `BT 12 -.5 Td%up\r3 4 Td ET` (actual CR), the word ranges are [0,2), [10,12), [20,22) and
[23,25). The two moves receive (12, −0.5) and (3, 4). EOF is 25. In `pipeline-shows`, the name
`/R#32` becomes bytes 52 32 in hex. The two shows yield 78 and 4c. The array [23,44) holds byte
61, adjustment −20, byte 42, adjustment 3.5 and byte 29. `TJ` occupies [44,46). The final comment
takes EOF to 52. Both fragments and the generated cases are original and redistributable with Visceral.

### Reproducing the pipeline checks

With the pinned compiler and packages, run `blood --frozen test -k pipeline`. The normal CI suite
includes both [greeting PDFs and generated text objects](../tests/specification/page_content_tests.blood),
[scratch ownership](../tests/specification/pipeline_bytes_tests.blood), [generated groups](../tests/fuzz/pipeline_tests.blood),
[bounded refinement](../tests/verification/pipeline_refinement_tests.blood) and the independent pypdf cases.
All readers come from this package. No sibling checkout or extra Git fetch is needed.

The [filter sequence test](../tests/specification/page_content_tests.blood) uses Python zlib and
ASCII85 as independent encoders. It explicitly bounds the raw payload, decodes ASCII85, inflates
zlib and calls `decoded`. The stream API supports unfiltered data and default Flate alone.
For ordered filters, use the separate [chain decoder](#filter-chains) before calling `decoded`.

## Numeric objects

Pass exactly one word to [`visceral.numbers.read`](../src/number.blood). The caller owns the half-open byte span and decides how to advance on success or failure. This reader has no cursor and cannot see the bytes outside its slice.

```text
offset     0  1  2  3  4  5  6  7  8  9
input      4  .     -  .  0  0  2     c
                    └───────────┘
input[3..8]         -.002  →  Real  −2 × 10⁻³
```

After an optional sign, there must be at least one ASCII digit. One period may appear before, between or after the digits. It makes the number a real, even in `4.`.

Run `make number-demo` to replay the [Blood example](../examples/numbers.blood) in `.reports/numbers.html`. It calls the scanner and passes each word directly to the number reader. The five words are a synthetic exercise, including a deliberate error. They may be redistributed with the project.

| Token | Result | Exact value |
| --- | --- | --- |
| `4` | Integer | 4 |
| `4.` | Real | 4 × 10⁰ |
| `-.002` | Real | −2 × 10⁻³ |
| `+120.00` | Real | 12 × 10¹ |
| `4.x` | Malformed | No value |

```sh
blood --frozen test --engine native --show-output -k 'number kinds side by side'
```

The optional [offline Chrome check](../examples/test_numbers.py) runs separately from CI. After `make number-demo`, use `uv run --no-project --with playwright==1.66.1 python examples/test_numbers.py`.

**Limits.** Section 7.3.3 permits implementation limits. Annex C, Table C.1 gives typical values for 32-bit systems. Visceral uses a signed 64-bit integer or an exact decimal `coefficient × 10^exponent`. For a real, remove trailing coefficient zeroes before applying the signed 64-bit coefficient and signed 8-bit exponent limits (−128 through 127). Real zero is always `(0, 0)`. Integer zero is `0`. This representation loses spelling, including a minus sign on zero. Keep the original span if you need it.

`Error.Malformed` covers an empty token, missing digits, extra punctuation, embedded whitespace, radix and exponential syntax, and any other invalid byte. Syntax takes precedence over range, including for a very long numeric prefix. `Error.OutOfRange` means the complete spelling is legal but its exact normalised value does not fit. The reader uses linear time and constant extra space. It never rounds, wraps or substitutes zero on underflow.

## Name objects

Pass the absolute offset of a slash to [`visceral.names.read(input, start, mut output)`](../src/name.blood).
For example, the [`escaped-font-name` fragment](../tests/specification/content.json) begins with `/F#31 18 Tf`.
The reader writes `46 31` (F1) and returns `end = 5`, `written = 2`. Resume scanning at the space at byte 5.
The reference suite spells this name `/F1` to identify the operand type. The slash is syntax.

The first raw whitespace or delimiter ends the name and stays available to the caller. EOF also ends a complete name.
A lone slash gives zero bytes. `/F2+0` gives four. Each `#` requires two ASCII hex digits, in either case.
Decode exactly once, so `/#2320` gives the three bytes `#20`. Escaped separators such as `#2F` and `#20`
are data. Regular high bytes pass through unchanged. There is no character set conversion.

| Error | Condition |
| --- | --- |
| `Malformed` | Missing slash at the supplied offset, including an out-of-range start, a non-hex digit (even a separator), or forbidden `#00`. A raw NUL is whitespace. |
| `Unfinished` | EOF immediately after `#` or the first valid hex digit. |
| `OutputTooSmall` | A valid name exceeds the caller's decoded-byte capacity. |

The reader checks the spelling and counts decoded bytes before writing. Every error leaves the destination unchanged.
Capacity sets the implementation limit in decoded bytes. The two passes use linear time and constant extra space.
The [generated tests](../tests/fuzz/name_tests.blood) round-trip binary names, vary the destination and damage the last escape.
The restricted plain scanner and operator model keep their existing grammars.

## Hexadecimal strings

Pass the absolute offset of `<` to [`visceral.hex_strings.read(input, start, mut output)`](../src/hex_strings.blood).
It returns the exclusive absolute `end` just after the first `>` and the number of bytes `written`.
The caller supplies the opening delimiter and resumes at `end`. The plain tokenizer and outer scanner are unchanged.

The [`odd-hex-digit-padded-on-right` example](../tests/specification/content.json) uses `<41 4> Tj`.
At offset 0 the reader writes `41 40`, returns `end = 6` and leaves the space and `Tj` for the caller.
Digits are ASCII, in either case. The six [PDF whitespace bytes](#byte-classification) can occur anywhere between the brackets.
A final unpaired digit becomes the high half of a byte with a zero low half. Empty strings and arbitrary binary results are valid.

| Error | Meaning |
| --- | --- |
| `Malformed` | Offset out of bounds, wrong opener or invalid body byte, including percent and vertical tab |
| `Dictionary` | The two bytes at the opener are `<<` |
| `Unfinished` | Input ended after a valid prefix without a closing bracket |
| `OutputTooSmall` | A valid string needs more room than the caller supplied |

The reader validates syntax and counts digits before writing. On error the output stays unchanged.
It uses linear time and constant extra space. [Fuzz cases](../tests/fuzz/hex_string_tests.blood) start with binary values,
vary their spellings and check offsets, truncation, bad bytes and output bounds.

## Bounded streams

Pass the byte offset of the **s** in a known `stream` keyword, the resolved encoded `/Length`, filter and decoded byte budget to [the reader](../src/streams.blood).
For object 5 in [hello-flate.pdf](../fixtures/synthetic/hello-flate.pdf) the call is

```blood
let stream = visceral.streams.read(pdf, 393, 52, .FlateDecode, 44)?
```

The encoded bytes occupy `[stream.start, stream.end)`, here `[400,452)`. `stream.decoded` owns 44 bytes.
`stream.next` is 462, just after `endstream`. The caller owns the surrounding syntax, including `endobj`.
The [unfiltered twin](../fixtures/synthetic/hello.pdf) starts the keyword at 372, stores the same 44 bytes at `[379,423)` and resumes at 433.

Under §§7.3.8.1–2 and Table 5 the opening EOL is LF or CRLF. Only the encoded length locates the end of the data.
A single optional CR, LF or CRLF outside the declared length may precede the exact closing keyword.
The [file reader compatibility modes](file-reader.md#counted-flate-line-endings) leave this raw API strict. The next byte must be PDF whitespace or a delimiter, or the input must end.
For example, `>>stream\r\n\x00\nendstream\n%X\r\nendstream\nendobj` at offset 2 with length 14 returns
`000a656e6473747265616d0a2558` from `[10,24)` and resumes at 35. The apparent first marker is data.

| Failure | Meaning |
| --- | --- |
| `InvalidStart`, `InvalidEol` | Invalid offset or opening keyword, or missing required line break |
| `Truncated`, `InvalidEnd` | Declared length exceeds the remaining input, or the marker at that extent is malformed |
| `UnsupportedFilter` | Caller supplied `.Unsupported` for a filter or parameter combination outside this subset |
| `OutputTooLarge` | The unfiltered copy or zlib output would exceed the caller's cap, including at finalization |
| `Flate(error)` | Blood's zlib error, including malformed data, invalid checksum or block limit |

Framing is checked first. Failure returns no bytes or next cursor. Use `.Unfiltered` for raw bytes or `.FlateDecode` for exactly one zlib member with default parameters (§7.4.4).
The caller must resolve the dictionary, exclude external streams and handle encryption before calling. For multiple filters use the [chain decoder](#filter-chains) on the encoded extent.
[Indexed object loading](indexed-objects.md) supplies a framed byte range and dictionary. Predictors and filter chains are outside this reader.
The output limit is per call. It bounds the decoded length and does not account for decoder workspace or other objects.

## Dictionaries and references

Call [`visceral.objects.read(input, mut at, mut nodes, mut bytes, reader)`](../src/objects.blood)
at an outer byte boundary. It skips leading trivia and reads one complete object. The new cursor is
its exclusive end. On any error the cursor is unchanged and both scratch buffers must be discarded.
An unfinished container at the slice end fails. At top level `4 9` returns the first integer and leaves
the caller at its end. A later `R` beyond the supplied slice cannot change that result.

For `xx<</K[4 9 2 R<</X null>>]>>!` starting at 2, the dictionary ends at 28, before `!`.
Read the first `count` nodes in preorder. Each node's `next` skips its entire subtree.
Keys precede their values. `source` is an absolute half-open range in the input.
A `Bytes` value has a second range in `bytes[0..written]`, tagged as name, literal or hex.

| Node | Source | Value | Next |
| ---: | --- | --- | ---: |
| 0 | [2,28) | Dictionary | 8 |
| 1 | [4,6) | Name K | 2 |
| 2 | [6,26) | Array | 8 |
| 3 | [7,8) | Integer 4 | 4 |
| 4 | [9,14) | Reference to object 9, generation 2 | 5 |
| 5 | [14,25) | Dictionary | 8 |
| 6 | [16,18) | Name X | 7 |
| 7 | [19,23) | Null | 8 |

`lookup(nodes, bytes, dictionary_index, key)` compares the decoded key bytes without the slash.
Order and spelling have no semantic effect. Empty names are legal. Reusing a decoded name in the same
dictionary rejects the object, even after null. A direct null stays in the source tree and counts
towards limits. Lookup treats that entry as absent. Arrays retain null elements.

The lexical scanner skips comments and whitespace between fields. Two numeric words followed by
the exact word `R` must form a positive integer object number and an integer generation from 0 to
65,535 (§§7.3.10 and 7.5.4). Signed and padded integers follow §7.3.3. A generation at the free-list
limit can be represented without asserting that the object exists. The [numeric limits](#numeric-objects)
apply. Otherwise the first number stands alone. This is object syntax. Page operators, `obj` wrappers,
stream bodies, xref lookup and treating undefined targets as null belong to other layers.

The `Reader` contract accepts the original input, type, opener offset and a bounded output suffix.
It must validate one byte token, returning its absolute end and decoded length. The assembler checks
progress, bounds and delimiter handoff. It trusts the supplied decoding and matching of nested literals.
`Bare {}` accepts unescaped names and returns `Unavailable` for escapes, literals and hex strings.
[`Full {}`](../src/object_reader.blood) links the name, literal and hex readers. It preserves unfinished
input and capacity failures and reports invalid syntax as `Malformed`. The assembler tests also inject
decoded tokens independently of those readers.

Local limits are 64 simultaneously open containers and 4,095 entries per dictionary.
The document loader can opt into a [larger direct Form resource map](page-text.md#adjustment-only-clipping-and-large-figures).
Caller slices bound
the total node count (including keys) and decoded bytes. The iterative reader uses unfinished nodes to
link parents. Duplicate detection compares decoded direct keys. After 32 direct entries,
a reusable 1 KiB bitmap can rule out duplicates without scanning. A bucket hit still requires exact
comparison. The strict reader enforces the entry limit in the full scan. During duplicate recovery,
each open dictionary counts all input pairs. Removed subtrees still consume the node and byte budgets.
Compaction invalidates the bitmap because indices may be reused and a full scan at or above
8,190 nodes can skip a bitmap update. The [page regression](../tests/specification/autocad_tests.blood)
checks the last `Contents` reference and its text on both sides of that threshold. MuPDF 1.26.7
and PDFium (pypdfium2 5.16.1) both extract `A` with 8,123, 8,124 and 8,125 array elements.
Nested dictionaries may displace the bitmap, so worst-case comparisons remain quadratic. Lookup always scans the direct keys.

The standalone object, `dictionary-operand` stream, playground sample and generated cases are original
synthetic examples redistributable with this project. The [pypdf check](../tests/differential/reference.py)
reads the standalone object without resolving its reference. The stream exercises an escaped dictionary
key in a marked-content property list. [Fuzz tests](../tests/fuzz/object_tests.blood) vary nested containers,
order, values, separators, byte mutations and output sizes.

## Text instructions

### Content pipeline contract

Start a logical content stream with `visceral.instructions.State {}`. Use one state and stable decoded
byte buffer across a page's ordered Contents fragments. The caller owns the cursor, delimits the
tokens in order and supplies validated types. Use `Number` for integer and real tokens, `Bytes` for
literal or hex strings and `TextArray` for flat arrays of strings and numbers. Keep the original half-open
ranges in that buffer. The assembler decodes colour names to check the signature. It leaves
string contents and font names to the caller.

[`identify(word)`](../src/instructions.blood) recognizes exact bytes without context. Pass each token,
including every operator as a `Word`, to `step(mut state, source, token)`. Each operand returns
`None`. A valid operator emits one `Instruction` with the original word and ordered operand spans
and clears all slots. For example, `0 1 -1 0 +12 .75 cm` emits `Concat` at `[17,19)` with six numbers
at `[0,1)`, `[2,3)`, `[4,6)`, `[7,8)`, `[9,12)` and `[13,16)`. The caller's next byte is 19.
Retain these exact slices for numeric interpretation. Each quote also emits a single instruction.

| Word | Operands in source order | Allowed context |
| --- | --- | --- |
| [`BX` / `EX`](#compatibility-sections) | None | Either, balanced within each source |
| `q` / `Q` | None | Outside text, save / restore |
| `cm` | Six numbers | Outside text |
| `Do` | Name | Outside text, Extended only |
| [`sh`](#shading-paint) | Name | Outside text and paths, Extended only |
| `w`, `J`, `j`, `M`, `i` | One number, restricted below | Either |
| `d` | [Dash array, numeric phase](#line-dash-patterns) | Either |
| `ri` | Name | Either |
| `gs` | Name | Either, invalidates the known font |
| `g` / `G` | Gray | Either |
| `rg` / `RG` | Red, green, blue | Either |
| `k` / `K` | Cyan, magenta, yellow, black | Either |
| `cs` / `CS` | One name for nonstroking / stroking operations | Either |
| `sc` / `SC`, `scn` / `SCN` | [Depends on the selected colour space](#colour-spaces) | Either |
| `BT` / `ET` | None | Outside / inside text |
| `Tf` | Name, Number | Either, selects a font |
| `Tc`, `Tw`, `Tz`, `TL`, `Tr`, `Ts` | One number | Either |
| `Td`, `TD` | Number, Number | Inside text |
| `Tm` | Six numbers | Inside text |
| `T*` | None | Inside text |
| `Tj`, `'` | Bytes | Inside text with a selected font |
| `"` | Number, Number, Bytes | Inside text with a selected font |
| `TJ` | TextArray | Inside text with a selected font |

ISO 32000-1 §8.2 Figure 9 and Tables 51, 57, 74, 77, 87, 105–109 govern these signatures. The assembler rereads
only constrained numeric parameters with the [exact number reader](#numeric-objects). It requires
integer `J` and `j` in 0–2, integer `Tr` in 0–7, nonnegative `w` and `i` in 0–100 inclusive. This
strict input policy rejects out-of-range values before rendering and sets a local minimum of 1 for
`M`. Once a text object enters a clipping mode (4–7), it must stay in clipping modes until `ET`
(§9.3.6). Font selection, the clipping flag and both colour spaces persist across text objects.
Each `q` saves these values and `Q` restores them in reverse order. The local limit is 32 frames.

Stop on the first error. A rejected step emits nothing and preserves all pending tokens and state.
`InvalidSpan` covers empty, reversed or out-of-buffer ranges and overlap with a pending operand.
The caller maintains order across instructions. `Operands` covers a seventh operand and invalid
signatures or constrained values. `TextScope`, `MissingFont`, `Underflow` and `StackLimit` report
context and stack failures. At the end of all fragments require `complete(state)`. Empty input
succeeds. Pending operands, open text, unfinished paths or unmatched saves fail.

Extended also accepts the [path operators](#path-instructions).
Outside [compatibility sections](#compatibility-sections) every other spelling returns
`Unsupported`, including inline image and marked-content operators at this layer. `State { profile: .TextOnly }` retains the original two slots and six words `BT ET Tf Td Tj TJ`.
Choose the profile once. Downstream consumers matching enums exhaustively must handle the new
operators, errors and `Three` through `Six` variants. All operand counts through six can be emitted.

The assembler retains only state needed for validation. Consumers apply the emitted values, including
matrix concatenation for `cm`, replacement for `Tm`, leading for `TD`, word then character spacing for
`"`, and restoration of their own parameters at `Q`. Resource resolution, drawing and text extraction
are outside this interface. [Generated cases](../tests/fuzz/graphics_tests.blood) vary number spellings,
gaps, bad slots, font selection and clipping through the full stack limit.

### Line dash patterns

Section 8.4.3.6 and Table 57 define `array phase d`. In the Extended profile the entire array
occupies one operand slot. An empty array is valid. Every length in a nonempty array must be
nonnegative and at least one must be positive. The sign restriction applies to lengths.
The parser preserves the numeric phase, including fractional, signed and multi-cycle offsets.
It leaves odd patterns intact and does no cycling, summing or drawing.

The [array reader](#tj-arrays) accepts strings and numbers before the word is known.
Both operators retain the existing `TextArray` representation. For `Dash`, each `Adjustment`
holds a length in user space units. The assembler checks the array span again at `d`, so a string,
negative length or all-zero pattern fails with `Operands` at the word. Malformed arrays and
numeric overflows within them fail at the opening bracket. A malformed numeric phase fails
at its own token. Numeric-only arrays need no string scratch. The same arrays may still contain
negative or all-zero adjustments for `TJ`.

In the original, redistributable [`line-dashes` fragment](../tests/specification/content.json)
`q [3 0 .5] 1.25 d [] 0 d Q`, the first `Dash` at [16,17) uses the array [2,10) and phase [11,15).
The second at [23,24) resets to a solid line. The final cursor after `Q` is 26.
The [reference check](#reference-checks) compares both arrays and phases with pypdf.

### Named graphics state

ISO 32000-1 §§8.2 and 8.4.5, Tables 51, 57 and 58 allow `gs` inside or outside a text object.
An unfinished path rejects it with `PathScope`. Extended emits `ExtGState` with one name.
A consumer applying the instruction must look it up in the current resources' `/ExtGState`
dictionary. An entry may set `/Font` to a font and size.
The assembler has no resource lookup, so it clears the current known-font flag even for a
resource that only changes opacity. It leaves text scope, clipping and saved frames intact.
All four text shows fail with `MissingFont` until `Tf` selects a font or `Q` restores a known one.
Consumers must likewise save and restore their font bindings and avoid decoding with a stale
binding. No dictionary, transparency or font effect is inferred from the name.
The [page executor](page-text.md#selecting-a-mapping) can check the actual resource.

In the original, redistributable `opacity-after-font` example,
`BT /F 9 Tf /a#30 gs (A) Tj ET`, `gs` ends at 19. The page resource
`/a0` resolves to `<</Type/ExtGState/ca .5>>`. The WinAnsi font survives,
so both page APIs read byte `41` at [20,23), emit U+0041 and finish at 29.
With a font-setting or unresolved state the show fails at [24,26).

In the original, redistributable [example](../tests/specification/content.json)
`/A 9 Tf q /a#30 gs Q BT(x)Tj ET`, the name at [10,15) decodes to bytes `61 30`.
The word spans [16,18). Resume at 18. The restore at [19,20) makes the earlier font
available for byte `78` and the stream ends at 31. In `/A 9 Tf BT /a0 gs (x)Tj ET`
the show fails at [21,23) and the pipeline returns no instructions.

### Shading paint

ISO 32000-1 §8.7.4.2 Table 77 and §8.2 Figure 9 allow `sh` at page level.
Extended emits `Shading` with one name. It consumes the operand and preserves
the font, colours, clipping and saved frames. A wrong signature fails with
`Operands` before scope checks. An open text object gives `TextScope` and
an unfinished path gives `PathScope`. TextOnly reports `Unsupported`.

In the original, redistributable [example](../tests/specification/content.json)
`/F 9 Tf /S#31 sh BT(A)Tj ET`, [8,13) decodes to name bytes `53 31`.
The word spans [14,16). Resume at 16. The string at [19,22) yields byte
`41` and the final cursor is 27. A renderer would look up S1 in the current
`/Shading` resources. [Page and Form text extraction](page-text.md#tagged-page-text)
leaves the resource unresolved and counts the paint for marked membership.

### Path instructions

The Extended profile follows §8.2 Figure 9 and §8.5 Tables 59–61. Use the same
[assembler](../src/instructions.blood) and validated number tokens as for `cm`.

| Word | Numeric operands | Effect on [State.path](../src/paths.blood) |
| --- | --- | --- |
| `m`, `re` | 2, 4 respectively | Begin a path or another subpath. A rectangle is closed. |
| `l`, `c`, `v`, `y`, `h` | 2, 6, 4, 4, 0 respectively | Continue a path. Closing a subpath leaves a current point. |
| `W`, `W*` | 0 | Request nonzero or even-odd clipping on termination. |
| `S`, `s`, `f`, `F`, `f*`, `B`, `B*`, `b`, `b*`, `n` | 0 | End the path and return to page level. Only `n` leaves it unpainted. |

For `0 -.5 40 20 re W* n`, `Rectangle` at [12,14) retains four spans in x, y, width,
height order at [0,1), [2,5), [6,8), [9,11). `ClipEvenOdd` at [15,17) leaves a pending
clip. `EndPath` at [18,19) ends the path and the next byte is 19. Consumers apply
the intersection after painting or at `n`, and save and restore their clipping region
with `q` and `Q`. The assembler stores no coordinates or regions. It emits every word,
including repeated moves or closes and the obsolete `F` spelling. Signed and zero
dimensions are legal. There is no segment buffer or additional segment limit.

Table 60 defines `n` as a painting no-op. As a compatibility rule, Extended also
accepts a redundant `n` at page level when there is no path to discard. It emits
`EndPath` with no operands and leaves the graphics state and font unchanged.
In `/F1 9 Tf n n BT (A) Tj ET` the two words occupy [9,10) and [11,12).
The string occupies [16,19) and the final cursor is 25. TextOnly rejects `n`.

Section 8.5.2 requires construction before painting. As a compatibility rule,
Extended accepts an operand-free `S` at page level with no current path.
There are no segments or subpaths to stroke (§8.5.3.2, Table 60). This differs
from a constructed zero-length subpath, which may paint with round caps.
The assembler emits `Stroke` with its original span, leaves the path empty and
preserves the font and graphics state. In the original, redistributable
[empty-stroke example](../tests/specification/path_pipeline_tests.blood)
`/F1 9 Tf S S BT (A) Tj ET`, the strokes occupy [9,10) and [11,12).
The string at [16,19) yields byte `41` and the final cursor is 25.
TextOnly rejects `S`. Extra operands fail with `Operands`.

After signature checks, path operators inside text fail with `TextScope`.
`PathScope` rejects continuation, clipping or other painting without a path, unrelated
graphics operators during construction and further graphics operations before termination after a clip.
Compatibility markers and ignored extensions preserve the current path. Operand tokens buffer as usual until
the word or the six-slot bound. Neither `Building`, `Nonzero` nor `EvenOdd` is
complete at EOF. The text rendering flag `State.clipping` remains independent.
[Generated checks](../tests/fuzz/path_tests.blood) vary the coordinate types and spans.
The path fragments in [content.json](../tests/specification/content.json) are original
synthetic inputs distributed with this repository.

### Path recovery

Section 8.2 Figure 9 and §§8.5.2–4 require construction before painting and
place a clip after the last construction operator. For text extraction from
files that depart from this order, set `page_text.Limits.allow_path_recovery`
or start the Extended assembler with `instructions.State.allow_path_recovery`
set to `true`. Keep the choice fixed for the source. Both default to `false`.
This local compatibility rule preserves each instruction and its byte spans
in input order. It makes no claim about rendering a nonconforming file.

| Input outside text | Opt-in interpretation |
| --- | --- |
| `f F f* B B*` with no current path | Emit the operand-free fill or fill and stroke. With no subpath there is no painted member in a marked sequence. The close variants `s b b*` still need a current point. |
| `g G rg RG k K w` during ordinary construction | Validate the numbers and ranges as usual (§8.4.4 Table 57, §8.6.8 Table 74). Preserve the current path and apply the usual channel selection. A pending clip still forbids parameter changes. |
| `gs` during ordinary construction | Requires `allow_path_state` as well. Keep the path, validate the name and invalidate the selected font unless the page reader verifies that the state preserves it. A pending clip still rejects `gs`. |
| `W` or `W*` before geometry | Remember the rule in `AwaitNonzero` or `AwaitEvenOdd`. Require `m` or `re`, then retain `BuildingNonzero` or `BuildingEvenOdd` across construction. Only `n` may finish this clip. It counts as clipping in marked content (§14.6.3). |

No path may cross a mark, text object, save, restore, transformation or
Form call. Missing current points, a second clip and a bare `W n` still fail
with `PathScope`. Open paths fail at EOF. The existing operand, graphics
stack, marked depth and output limits still apply. TextOnly rejects path words.

The original, redistributable [examples](../tests/specification/content.json)
each produce one WinAnsi `A` (raw byte `41`). The [reference runner](../tests/differential/reference.py)
checks the separate operators and operands against pypdf. The [page tests](../tests/specification/marked_clip_tests.blood)
also check scope, offsets, colour restoration across a Form and clipping membership.

| Stream | Default error byte | String range | Final cursor with recovery |
| --- | ---: | --- | ---: |
| `/F 9 Tf B f BT (A) Tj ET` | 8 | [15,18) | 24 |
| `/F 9 Tf q 0 0 m 1 0 0 rg 0 w 2 3 l B Q BT (A) Tj ET` | 22 | [42,45) | 51 |
| `/F 9 Tf W 0 0 m 1 1 l h n BT (A) Tj ET` | 8 | [29,32) | 38 |

### Device colours

In `Extended`, lowercase `g rg k` select the nonstroking (fill) colour space and value.
Uppercase `G RG K` select the stroking ones. The corresponding operators are
`FillGray`, `FillRGB`, `FillCMYK` and `StrokeGray`, `StrokeRGB`, `StrokeCMYK`.
They work at page level and inside text objects, even before font selection.
Each component must be a [number](#numeric-objects) in [0, 1] (§§8.6.4.2–4 and 8.6.8, Table 74).
Gray runs from black to white, RGB measures intensity and CMYK measures ink concentration.
The [validator](../src/device_colour.blood) checks each component exactly. A wrong count,
wrong type or out-of-range value fails with `Operands` at the word without consuming the pending
operands. The original spellings survive, including signed zero. There is no clamping.

For `0 .25 1 rg 1 0 .5 .75 K`, `rg` at [8,10) emits three spans [0,1), [2,5), [6,7).
`K` at [22,23) emits four spans [11,12), [13,14), [15,17), [18,21). Resume at byte 23.
The assembler remembers DeviceRGB for subsequent `sc` or `scn` and DeviceCMYK for `SC` or `SCN`.
Each device operator changes only its own channel. The [combined tests](../tests/specification/colour_space_pipeline_tests.blood)
check all six operators in both scopes from all 25 initial pairs, including restoration by `Q`.
The caller applies the values and saves or restores them across `q` and `Q`. The assembler
does not resolve default colour spaces, implement overprint or render the result.
The original synthetic `device-colours` and `colour-pair` examples, [generated cases](../tests/fuzz/device_colour_tests.blood)
and benchmark may be redistributed with Visceral. pypdf checks the words and ordered operands.

### Colour spaces

Under §8.6.8 Table 74, `cs` selects the nonstroking space and `CS` selects the stroking space.
Both start in DeviceGray. The [assembler](../src/colour_spaces.blood) remembers the space category
needed to check subsequent instructions. A consumer applying an emitted selection must reset the
corresponding colour to its initial value even on reselection. Consumers maintain their own current
colour values, resource bindings and saved copies. Visceral performs no painting or colour conversion.

| Selected space | `sc` / `SC` | `scn` / `SCN` |
| --- | --- | --- |
| DeviceGray, DeviceRGB, DeviceCMYK | Respectively 1, 3 or 4 numbers in [0,1] | Same |
| Direct Pattern | Rejected | One pattern name |
| Resource, unresolved | 1, 3 or 4 numbers | 1–6 numbers, or 0–5 numbers followed by one pattern name |

The device checks compare exact decimals without rounding. Name comparisons use decoded,
case-sensitive bytes. The local limit is 127 decoded bytes per colour space or pattern name.
Any other space name denotes a resource. Only the possible operand shapes can be checked without
the resource dictionary. In particular, a named space may use DeviceN, Indexed, ICCBased or an
underlying space for an uncoloured pattern (§8.7.3.3). The six-slot limit includes any final name.
The reader cannot establish resource existence, component counts or ranges for a specific named
space, default space substitutions, or pattern type and paint type. The decoded pipeline preserves
the names, numbers and original ranges for subsequent interpretation. Unsupported spellings fail
at the word. Invalid signatures and overlong colour names fail there with `Operands`. Malformed name
escapes, insufficient scratch and a seventh operand are earlier syntax failures.

In the original, redistributable `colour-spaces` and `pattern-operands` fragments,
[pypdf checks](../tests/differential/reference.py) the instructions and decoded operands.
In the first, `/DeviceR#47B` at [0,12) decodes to DeviceRGB. `cs` at [13,15) selects it.
`/C#30 CS` selects C0 between `q` and `Q`. The text show at [60,62) retains byte 41 hex.
The final `0 SC` ends at byte 72, after restoration to DeviceGray. The [Blood tests](../tests/specification/colour_space_pipeline_tests.blood)
also split that input between two streams in the original synthetic reader fixture.
[Generated cases](../tests/fuzz/colour_space_tests.blood) vary the operands and restore both channels
through all 32 frames.

## Compatibility sections

ISO 32000-1 §7.8.2 Table 32 allows nested `BX` and `EX` pairs. The [Extended
assembler](../src/instructions.blood) counts open sections independently of text,
paths, marked content and graphics saves. Both markers require empty operands.
Each form starts at zero and must balance its own sections. An unmatched `EX`
reports `Underflow`, an open section at EOF reports incomplete input and the
33rd simultaneous `BX` reports `StackLimit`. The bound is local policy.

Within a section, an unknown printable ASCII keyword consumes just its own
group and emits `Extension` for source inspection. It does no work during text
extraction. The ordinary six-slot bound, token grammar and array restrictions
still apply. Malformed operands and structural keywords such as `R` fail.
Known operators keep their validation and effects. In particular, the assembler
does not classify Annex A shading, Type 3, marked-content or inline image words
as extensions. The tagged and image readers retain their existing contracts.
Outside the section an unknown word reports `Unsupported`.

The original, redistributable [compatibility-sections example](../tests/specification/content.json)
uses `BT /F 9 Tf BX (A) Tj BX 1 (EX) ZZ EX /N XY (B) Tj EX (C) Tj ET`.
The string bytes `45 58` belong to `ZZ`. The outer section still covers `XY`.
The final cursor is 62. Both page APIs extract `41 42 43` from [14,17),
[43,46) and [53,56). [Generated cases](../tests/fuzz/compatibility_tests.blood)
vary nesting, separators, operands and truncation.

## Marked content

For decoded content, start at byte zero with `visceral.marked.State {}`. Call
[`visceral.marked.next(input, mut at, mut state, mut scratch, mut nodes, max_depth)`](../src/marked.blood)
through `None` on the same source. For an array of page streams, supply their concatenated decoded bytes.
Each successful call returns one event with absolute half-open ranges and owned bytes.

- `Point` gives the decoded name and word span for `MP` (§14.6.1). It changes
  neither the stack nor the character stream. `DP` remains unsupported.
- `Begin` gives the decoded tag, operator span and either no properties (`BMC`), a decoded resource
  name or an inline dictionary span (`BDC`). The event reader leaves named lists for
  [tagged page extraction](page-text.md#tagged-page-text). Inline values must be direct,
  including inside arrays. Use the dictionary range to revisit other entries with the object reader.
- A direct `ActualText` string preserves its original range and decoded string bytes. Null means absent.
  The reader exposes this key regardless of tag. Section 14.9.4 defines replacement semantics for
  `Span`. The [tagged page extractor](page-text.md#tagged-page-text) performs substitution.
  The event reader leaves the bytes undecoded.
- `End` gives the `EMC` span. Use a caller stack to associate each end with the innermost begin.
  Marks can enclose text objects or nest inside them. Crossing a `BT` or `ET` boundary fails.
- `Ordinary` carries a validated [extended instruction](#text-instructions). Unknown words fail outside compatibility sections.
  Choose the ordinary instruction profile once, with `Extended` as the default. Both profiles of the
  standalone pipeline reject marked content. Only the marked reader handles these boundaries.

Keep the same depth limit throughout. The scratch byte slice must fit each individual token, all decoded
bytes of one inline dictionary or all strings in one text array. Supply enough object nodes for the
largest dictionary, including keys. The [object limits](#dictionaries-and-references) also apply.
An error leaves the cursor and state unchanged. Discard scratch contents. Only successful EOF confirms
balanced scopes, text, paths and saved graphics state. Stop at the first error or retry with more storage.

A mark can surround a complete path. During construction or after `W` or `W*`, a well-formed
`MP`, `BMC`, named or inline `BDC`, `EMC`, `gs`, `d`, `Do`, `sh` or colour instruction fails with `Operator(PathScope)` at the word
(§8.2 Figure 9 and §14.6.1). This check precedes the depth and underflow checks. The reader reports
events in source order. It does not determine clipping membership or enforce the restriction on
`q` and `Q` in marked clipping sequences (§14.6.3). The [tagged page
extractor](page-text.md#tagged-page-text) checks both when the sequence closes.

The original redistributable [marked-graphics example](../tests/specification/marked_graphics_tests.blood)
encloses a rectangle, `W* n`, an RGB fill, a text object and a CMYK stroke. Inside the text object,
the inline `ActualText` at [65,68) yields byte 41 in hex. The double quote at [82,83) retains
the shown byte 42. After 15 events the cursor is at byte 106. The
[generated cases](../tests/fuzz/marked_graphics_tests.blood) vary nesting, comments, path termination
and interruptions.

The original redistributable [examples](../tests/specification/content.json) isolate a named list and
the shape of a Span in RFC 9279 without copying any page content. In `marked-actual-text`, the
string at [21,31) yields `fe ff 00 41`. The cursor reaches 38 after `BDC` and 42 after `EMC`.
[Generated examples](../tests/fuzz/marked_tests.blood) vary nesting, spelling, gaps, cuts and operator suffixes.

## TJ arrays

Call [`visceral.tj.read(input, start, mut elements, mut output, decode)`](../src/tj.blood) at the opening `[` in decoded content. Section 7.3.6 permits empty arrays and preserves order. Section 9.4.3 restricts each element of a `TJ` operand to a string or number. An adjustment retains the exact [numeric value](#numeric-objects) and its sign. The text instruction interpreter owns positioning and the following operator.

In the [mixed example](../tests/specification/content.json) `[(A) -120 <42>] TJ`, the result has `source = [0,15)`, `count = 3` and `written = 2`. Resume scanning at `source.end`. Each source span is absolute and excludes its end. Each `Bytes` range indexes the caller's decoded output.

| Source | Value | Output |
| --- | --- | --- |
| `[1,4)` | `Bytes([0,1))` | `41` |
| `[5,9)` | `Adjustment(Integer(-120))` | |
| `[10,14)` | `Bytes([1,2))` | `42` |

The [scanner](../src/boundaries.blood) skips outer comments and whitespace. The reader hands each `(` or `<` to a trusted string decoder with the full input, absolute opener and remaining output slice. That decoder validates exactly one string, writes its bytes at the start of the slice and returns the absolute exclusive end and relative byte count. The callback below dispatches to the literal and hexadecimal string readers. The [unit cases](../tests/specification/tj_tests.blood) and [fuzzer](../tests/fuzz/tj_tests.blood) supply prevalidated strings. The fixed [playground example](../playground/README.md#inspect-bytes) obtains its string bytes from pdf-lib.

On failure discard both scratch buffers. No validated array or next cursor is returned. A missing opener gives `ExpectedArray`. EOF before the closing bracket gives `Unfinished`. After checking for the close, each new token requires an element slot (`ElementsFull`) before validation. Invalid elements give `Malformed`, including nested arrays, dictionaries, names, booleans and bad numeric syntax. Numeric limits give `OutOfRange`. String errors propagate in decoder order, so a short buffer (`OutputTooSmall`) can precede an unfinished string. An impossible cursor, mismatched closer or excessive byte count gives `InvalidStringResult`. These checks cannot detect a decoder that returns the wrong bytes within plausible bounds.

With both string readers present, the following callback connects their `read` APIs. Pass `strings` as the last argument of `visceral.tj.read`.

```blood
namespace visceral.tj

pub fn strings(input: [u8], start: u64, mut output: [u8]) -> Result<Decoded, Error> {
    if start >= input.len() { return .Err(.Malformed) }
    if input[start] == '(' {
        return match try visceral.literals.read(input, start, mut output) {
            .Ok(s) => .Ok(.{ end: s.end, written: s.written }),
            .Err(.Unfinished) => .Err(.Unfinished),
            .Err(.OutputTooSmall) => .Err(.OutputTooSmall),
            .Err(.Malformed) => .Err(.Malformed),
        }
    }
    match try visceral.hex_strings.read(input, start, mut output) {
        .Ok(s) => .Ok(.{ end: s.end, written: s.written }),
        .Err(.Unfinished) => .Err(.Unfinished),
        .Err(.OutputTooSmall) => .Err(.OutputTooSmall),
        .Err(.Malformed) | .Err(.Dictionary) => .Err(.Malformed),
    }
}
```

## Filter chains

[Chain decoding](../src/filters.blood) takes an exact encoded slice and the two resolved values from
one successful [object parse](#dictionaries-and-references). The optional indices use the same node and decoded
byte buffers as `objects.lookup`. Pass the returned indices directly for a dictionary with direct values.

```blood
let filter = visceral.objects.lookup(nodes, bytes, root, b"Filter")
let parms = visceral.objects.lookup(nodes, bytes, root, b"DecodeParms")
let decoded = visceral.filters.decode(file[start..end], nodes, bytes, filter, parms,
    .{ filters: 8, intermediate: 1048576, output: 1048576 })?
```

For `/Filter [/ASCII85Decode /FlateDecode] /DecodeParms [null <</Predictor 1>>]`,
the [21 bytes](../tests/specification/filter_chain_tests.blood) `GapQj0N#nk#R184M?/M~>` decode
to a 15-byte zlib member, then to `33 20 34 20 6d 20 53` (`3 4 m S`).
The caller owns the cursor, resolves references and the encoded extent, excludes external data and
handles encryption. No framing bytes are consumed. The legacy single-filter APIs are unchanged.

- Table 5 permits absent or null entries and zero, one or more filter names. No filters means an owned copy.
  Apply full names in declared order, including repetitions. Inline image abbreviations are unsupported.
- Omit default parameters or supply a dictionary for one filter. A parameter array requires a filter
  array of equal length. Each entry is null or a dictionary. An empty dictionary works for each supported filter.
  As elsewhere, a dictionary entry whose value is null is absent.
- Flate defaults to no prediction (absent or integer `/Predictor 1`) and accepts [PNG prediction](#png-prediction).
  Tables 8 and 10 reserve `Colors`, `BitsPerComponent` and `Columns` for prediction. TIFF predictor 2 is unsupported.
  Unknown filters and unsupported parameter dictionaries yield `UnsupportedFilter` and `UnsupportedParms`.
  Invalid types, counts and predictor values yield `MalformedFilter` or `MalformedParms`. Resolve
  `Unresolved` references before retrying.
- Planning checks the count (`FilterLimit`) and declarations before running a decoder.
  Each nonfinal stage has its own `intermediate` limit (`IntermediateLimit`).
  Identity and the final stage use `output` (`OutputLimit`). Limits count produced bytes.
  The borrowed input, plan, spare vector capacity and decoder workspace are separate.
  Two owned buffers alternate, so stages never copy the previous result. A decoder error
  (`Ascii85(status)`, `MalformedLzw` or `Flate(error)`) discards all output, even after successful earlier stages.

The drawing and binary inputs are original synthetic data redistributable with Visceral.
The [independent reference](../tests/differential/reference.py) checks both orders with pypdf.
[Python](../tests/differential/filter_chains.py) also encodes five payloads for each of the 63 orders
of length zero through five with `base64.a85encode` and `zlib.compress`. Run `make fuzz` to replay
[315 comparisons](../tests/fuzz/filter_chain_tests.blood), exact and short budgets, and byte mutations.

### LZW content streams

The document profile enables PDF LZW (§7.4.4) with 9–12 bit codes, explicit
clear and EOD codes, and EarlyChange 0 or 1 (default 1). Encoders must begin
with a clear-table code (§7.4.4.2). For compatibility the decoder also
accepts an initial literal with the same fresh dictionary. Each dictionary
entry points to a contiguous phrase in the already produced output. The
next-code case adds the previous phrase's first byte. Reject forward
references, nonzero final padding, missing EOD and unbounded growth.
Predictors other than 1 are unsupported for LZW. A sole framed LZW stage
may count a single endstream line separator under the same opt-in policy
as Flate. Raw filter chains require exact consumption.

[Hand-packed codes and boundary tests](../tests/specification/filter_chain_tests.blood)
cover resets, final padding, truncation, capacity and both width schedules.
The implementation is tested directly. Formal LZW refinement remains open.

### PNG prediction

For `/FlateDecode` with `/Predictor` 10 through 15, [Blood](../src/png.blood) reads a selector
at the start of **every** inflated row. The selector determines how to reconstruct the row, even
when it differs from the encoding preference in the dictionary (§7.4.4.4, Tables 8–10).
Selectors 0 through 4 mean None, Sub, Up, Average and Paeth respectively.
[PNG §6](https://www.rfc-editor.org/rfc/rfc2083#section-6) uses reconstructed neighboring
bytes, zeros outside the image and addition modulo 256.

For example, with `/Predictor 12 /Columns 5`, the [three synthetic xref rows](../tests/specification/png_tests.blood)
inflate to `02 000000ffff 02 01002a0101 02 0001d70000`. Up restores
`00 0000 ffff 01 002a 0000 01 0101 0000`. The caller supplies the 26 encoded bytes
and keeps the cursor. An output limit of 15 succeeds and 14 fails with `OutputLimit`.

- `Colors` and `Columns` default to 1 and must be positive integers. PDF 1.3 and later
  permit more than four components. `BitsPerComponent` defaults to 8 and accepts 1, 2, 4, 8 or 16.
  Round pixel bits and total row bits up to bytes separately. The former gives the distance
  to the left neighbor. Overflow of either unsigned 64-bit bit count yields `MalformedParms`.
- For row width W and stage budget B, inflate at most B + floor(B / W) bytes, saturating at
  the unsigned maximum. Compact in place, so no allocation depends on the declared row width
  alone. The extra space covers one selector per complete row. A limit failure during inflation
  takes precedence over row checks. Empty data means zero rows. Reject partial rows and unknown
  selectors with `MalformedPredictor`, without returning a prefix.

The xref rows, mixed selectors and [drawing](../tests/specification/content.json) are original
redistributable examples checked with [pypdf](../tests/differential/reference.py).
For packed pixels and wider color counts, [Python](../tests/differential/filter_chains.py) computes
deltas from original bytes and feeds 450 more chains to Blood. These checks cover geometry
outside the [two-row proof](../tests/verification/README.md#png-refinement).

## ASCII85Decode

Pass one encoded slice and a mutable destination to [`visceral.ascii85.decode`](../src/ascii85.blood).
The destination length is the caller's decoded budget. The decoder allocates nothing, scans once and uses constant space.
Each group produces at most four bytes. Its largest intermediate is 85⁵ − 1, which fits in a `u64`.
It checks the 32-bit word range and remaining destination space before writing a group.

- `Complete` means the entire input was consumed. Use the first `written` bytes as binary data.
  For example, `z87cURD Z~>` consumes 11 bytes and writes `00 00 00 00 48 65 6c 6c 6f`.
- On failure, `consumed` includes the last byte examined. `written` counts only completed groups.
  Discard the prefix. The first error wins, so `OutputLimit` can precede a later syntax error.
- The caller resolves the encoded extent (§7.3.8.2), excludes any framing EOL outside that extent,
  checks any required decoded size and chooses the next filter (§7.4.1). A budget is an upper bound.
  The decoder cannot infer an image size or detect an incorrectly short supplied extent ending in a valid marker.
  There is no stream discovery, dictionary dispatch, recovery or document-wide budget here.

Section 7.4.3 uses `!` through `u` and `z` at a group boundary. Encoders use `z` for a full zero word.
The reader also accepts the numerical spelling `!!!!!`. A single `>` is an ordinary digit.
Require an adjacent `~>` pair. Ignore all six §7.2.2 whitespace bytes around groups and between digits,
including whitespace after the marker. Reject any other trailing byte as excess data, even a second marker.
An absent marker gives `MissingEod`, a dangling or malformed tilde gives `BadEod`.
Adobe's opening frame `<~`, btoa's `y`, RFC 1924 and Z85 have no special interpretation.

A final group of *k* digits (two through four) yields *k*−1 bytes. A prefix of length *k* denotes an interval
of 85^(5−*k*) integers. Only a word ending in 5−*k* zero bytes can have come from the required binary
padding. Since 85 is smaller than 256, at most one such word fits. Clear the low bytes of the interval's
upper endpoint and check that the result is still in range. Reject impossible padding, one trailing digit,
overflow, misplaced `z` and illegal bytes separately.

The new drawing fragment, binary groups, zlib composition and generated data are original synthetic examples
redistributable with Visceral. The [reference runner](../tests/differential/reference.py) pins the encoded
drawing and checks pypdf's decoded bytes separately from the instruction comparison.
[`make fuzz`](../tests/differential/ascii85.py) also uses Python's `base64.a85encode` and `a85decode`
with PDF whitespace and no framing, folding or binary padding. Append PDF EOD for Blood only.
Python 3.12 accepts some impossible tails (for example `!"` maps to zero) and does not require PDF EOD in this mode.
Use it for valid data only. Replay with `python3 tests/differential/ascii85.py --seed 743`, or vary the seed.
The [mutation test](../tests/fuzz/ascii85_tests.blood) checks truncation, guarded slices and exact limits.

## ToUnicode CMaps

The document profile enables `allow_two_byte_interval` for composite fonts.
When an explicit mapping lies outside a single two-byte codespace rectangle
but within its unsigned endpoints, the reader splits the numeric interval
into at most three rectangles. When the final byte wraps, both numeric
endpoints must have explicit mappings. Byte width, overlap checks and
single-row range restrictions remain in force. Ordinary codespaces retain
the bytewise rules of §9.7.6.2. [Boundary cases](../tests/specification/tounicode_tests.blood)
and [generated lookups](../tests/fuzz/saved_index_tests.blood) check this
compatibility path separately from the strict model.

Pass one complete decoded ToUnicode stream to [`visceral.tounicode.read`](../src/tounicode.blood).
Success consumes the entire input (`map.end`, including trailing trivia). Errors return no map.
Call `visceral.tounicode.lookup(map, code)` with the original bytes of **one** character code.
ISO 32000-1 §9.10.2 puts the font's ToUnicode mapping first. The caller supplies the code boundaries
and checks font consistency (one byte for a simple font). Font selection, stream dictionaries including
`/UseCMap`, filters, page traversal, fallback encodings and text layout are outside this API.
Callers must reject or resolve inherited maps before using this standalone reader.

| Result | Meaning |
| --- | --- |
| `Mapped { scalars, start, end }` | Owned Unicode scalar sequence in order. Half-open byte span of the mapping from the first source bracket through the destination, or the selected string alone for an array. |
| `Unmapped` | Legal code with no mapping. The caller decides how to handle the gap. |
| `OutsideCodespace` | Wrong width or a byte outside the declared bounds. |

The [synthetic example](../tests/specification/content.json) named `tounicode` is an original,
redistributable 195-byte ASCII stream. Bytes [121, 141) contain `<0021> <0023> <03B1>`.
The input bytes `00 22` select the second value, U+03B2 (β). A single `22` is outside the codespace.
`00 07` maps to U+1F680, `00 41` maps to U+0065 U+0301 and `00 42` is unmapped.
The [pypdf check](../tests/differential/reference.py) independently reads all six mappings and the
mapping in the original, redistributable 160-byte example `tounicode-empty-blocks`.
It also checks the one-byte mappings of the provider's
[wide, unused and zero-padded codespace examples](page-fonts.md#wide-simple-font-codespace). This
standalone reader always enforces declared widths. The [Blood tests](../tests/specification/tounicode_tests.blood)
cover mixed widths, malformed input, exact limits and truncation. The [generated property](../tests/fuzz/tounicode_tests.blood)
compares independently encoded Unicode values with equivalent `bfchar`, sequential and array declarations
across different widths, block splits and separators, then damages one byte in each spelling.

### Empty mapping blocks

By default, a zero count is `Malformed`. [Adobe Technical Note 5014](https://github.com/adobe-type-tools/font-tech-notes/blob/main/pdfs/5014.CIDFont_Spec.pdf)
§7.4, pp. 71–72 specifies the upper bound of 100. The “one or more” example on p. 64 concerns
rearranged fonts. Visceral treats acceptance of zero as an explicit compatibility option.

Use `visceral.tounicode.read(input, allow_empty_cmap_blocks: true)` to accept
`0 beginbfchar endbfchar` and `0 beginbfrange endbfrange` after a valid codespace. Only whitespace
and comments may precede the matching end token. An empty block starts the mapping section,
consumes input and stores no entries. Later codespaces are invalid. At least one real mapping
is still required. Codespace and dictionary counts remain positive. In `tounicode-empty-blocks`,
the two empty blocks surround `<0022> <05D3>` at [104, 117). With the option enabled, `00 22`
maps to U+05D3 and the reader consumes all 160 bytes. See the [extraction tests](../tests/specification/empty_cmap_tests.blood)
and [page font option](page-fonts.md#bounds-and-errors).

### Complete BMP identity maps

Section 9.10.3 requires UTF-16BE. A single surrogate is invalid, even inside a
mechanically generated identity map. Strict mode rejects the entire stream.
With `allow_bmp_identity_holes: true`, the reader can use the 63,488 scalar codes
in a complete Basic Multilingual Plane (BMP) identity table. It requires a sole
`<0000> <ffff>` codespace and exactly 256 sequential ranges, each covering one
aligned row of 256 codes with its first code as its two-byte destination.
The eight surrogate rows participate in overlap checks and are removed only
after every row passes. Queries from D800 through DFFF return `Unmapped`.
No surrogate pair is inferred across codes. A missing row, changed destination
or extra mapping cannot qualify for this exception. The normal rules for
valid maps, including valid UTF-16BE pairs, remain unchanged.

The original redistributable [example](../fixtures/synthetic/bmp_identity.blood)
`tounicode-bmp` occupies 5,529 bytes. Code `03 b2` selects U+03B2 in
`<0300> <03ff> <0300>` at [143, 163). The [reference](../tests/differential/reference.py)
checks all 65,536 pypdf results. pypdf 6.21.4 preserves individual surrogates,
which cannot enter Visceral's scalar output. JSON null marks an unmapped probe.
The tagged corpus worker rejects a page that needs any omitted code.

### Legacy CIDSystemInfo headers

The independent `allow_legacy_cid_info: true` option accepts two leading
declarations immediately after `begincmap`. Both require an inline dictionary
with literal Registry and Ordering strings followed by Supplement 0, in that
order, and a closing `>> def`. The bare `CIDSystemInfo` spelling omits the
initial slash. The `/CIDSystemInfo` variant has a `def` after each field.
The parser recognises these as inert producer metadata. It never executes
PostScript, resolves a resource or changes a mapping. All other syntax and
limits still apply. An unsuccessful match leaves the strict reader's cursor intact.

In the original redistributable [cases](../tests/specification/content.json)
`tounicode-inline` and `tounicode-bare`, `00 22` selects U+0066 U+0069.
The declaration spans [159, 176) and [146, 163) respectively. Success consumes
195 and 182 bytes respectively. Strict mode reports `Unsupported` and `Malformed`.
Both options default to false. See [page fonts](page-fonts.md#bounds-and-errors)
for the extraction settings.

### CMap wrapper capacity

In the resource syntax of ISO 32000-1 §9.10.3 and Adobe Technical Note 5014,
the integer in `N dict begin` declares dictionary capacity. The mapping
counts belong to the individual blocks that follow. Visceral reads the
capacity as syntax. It never builds a dictionary of that size.

The strict local bound is 1–100. With `allow_large_cmap_dict: true`, only the
outer CIDInit wrapper accepts 1–256. Larger operands return `Limit`. Zero and
non-decimal spellings return `Malformed`. The CIDSystemInfo dictionary,
codespaces and mapping blocks retain their existing bounds. The reader
still requires the entire wrapper and validates every mapping.

The original redistributable [example](../tests/specification/content.json)
`tounicode-capacity` declares `256 dict begin` and one `bfchar` mapping.
Both pypdf and the opted-in reader map bytes `00 22` to π (U+03C0).
The declaration spans [242, 255) and the stream ends at byte 328.
Code `00 23` remains unmapped. A lone `22` is outside the codespace.

### Font paths in CMapName

ISO 32000-1 §9.10.3 refers to [Adobe Technical Note 5014](https://github.com/adobe-type-tools/font-tech-notes/blob/main/pdfs/5014.CIDFont_Spec.pdf)
for CMap syntax. Section 5, pp. 46–47 identifies `CMapName` as the resource name.
The `bfchar` and `bfrange` declarations determine the Unicode values. In some files
the name contains an unescaped font path. The slash delimiter splits the name,
so the strict reader reports `Malformed`.

The local option `allow_font_path_cmap_name: true` recognises this spelling only
in the paired CIDInit wrapper. The first declarations after `begincmap` must be
`/CMapName /<path> def /CMapType 2 def`. The path is at most 127 bytes after
the name introducer. It starts with `/` or an ASCII drive letter and `:/` and
ends in `.otf,000-UTF16`, `.ttf,000-UTF16` or `.ttc,000-UTF16`. Directory
components and the file stem are nonempty and use only ASCII letters, digits,
periods, hyphens, underscores or plus signs. Directories named `.`, `..`,
`UseCMap` or `usecmap` are excluded. Whitespace cannot join pieces of the name.
The parser never opens the path. A failed probe leaves the normal parser at
the original position. All mapping, codespace, wrapper and budget checks still apply.

In the original redistributable [example](../tests/specification/content.json)
`tounicode-font-path`, the name is `//fonts/demo.otf,000-UTF16`. The option
preserves all 345 input bytes. The mapping `<0022> <03A9>` occupies [259, 272).
The [pypdf reference](../tests/differential/reference.py) also reads `00 22` as
U+03A9 (Ω). Code `00 23` is unmapped and the one-byte `22` is outside the codespace.

### Font recovery examples

The [font cases](../tests/specification/font_recovery_tests.blood) use
original synthetic programs. With CNS1 supplement 4 and Identity-H,
`<07F508F816864A144A15>` yields 英格蘭繛 and one unmapped CID. The first
four characters are fixed by the [Adobe source](adobe-cmaps.md).
With a verified AdvP4C4E74 subset and `/Differences[90/C14/C014]`,
`(Z[)` yields U+2218 and an unmapped second byte. Only the exact name
`C14` occurs in the embedded charset. A declared ToUnicode hit stays
authoritative. The [map cases](../tests/specification/page_fonts_tests.blood)
exercise [split codespaces](page-fonts.md#wide-simple-font-codespace)
and paired quoted metadata. These are local compatibility rules.

The [original synthetic font cases](../tests/specification/frontier_fonts_tests.blood)
use §§9.7.5.2 and 9.10.2–3. With Adobe-Korea1-2 and Identity-H,
`<03500000FFFF>` at [11, 25) yields U+2082 and two unmapped CIDs,
with EOF at 31. The [reference digest](../tests/differential/reference.py)
covers all 18,352 CID slots including 276 unassigned ones. In the wrapped
simple-font split, byte `02` selects U+0066 U+0069 and a byte-zero
replacement followed by U+2212 selects the declared minus sign.

The existing page-text models do not establish the meaning of private
font names or the contents of the published Adobe tables. Coverage here
uses reviewed outlines, pinned data, direct parser assertions, conflicting
metadata and fault injection. It does not extend the formal proof bounds.

### Legacy CMap wrappers

ISO 32000-1 §9.10.3, example 1, shows a single resource name and the single
operator `defineresource`. Adobe Technical Note 5014 §5 describes the name
and registration separately from the mapping declarations. Some producers
leave delimiters or spaces in the name or write `define resource`. Strict
mode rejects these spellings as `Malformed`.

With `allow_legacy_cmap_wrapper: true`, only the paired CIDInit wrapper may
use these local exceptions. The initial declarations must be `/CMapName`
with the value and `def`, `/CMapType 2 def`, then
`/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def`
for either of the following names. The value after the leading slash is at
most 127 bytes and must end before whitespace.

- A horizontal identifier consists of an ASCII letter followed by letters,
  digits or hyphens, then `/H/65536/0/0,000-UTF16`. The identifier excludes
  `UseCMap` and `usecmap`.
- A path starts with `/`, or uses hyphens as directory separators and starts
  with `-` or a drive letter and `:-`. It includes a `Fonts`, `fonts` or
  `.fonts` directory and ends in `.otf,000-UTF16` or `.ttf,000-UTF16`.
  Directory components and the file stem are nonempty. The same directory
  exclusions as for [font paths](#font-paths-in-cmapname) apply. Components
  use ASCII letters, digits, underscores, periods and hyphens. At least one
  space is required. Each space must follow a letter or digit and precede
  an uppercase letter or digit.

Independently, the last registration may read
`CMapName currentdict /CMap define resource pop end end` with exactly one
ASCII space between `define` and `resource`. The reader never executes either
word. Failed name probes leave the normal cursor unchanged. All decoded
bytes still count against the budget and every entry must pass validation.

The option also reads the fixed header of AutoCAD's plot driver. It puts
`(\(Adobe\))`, `(\(UCS\))`, `(def)` and `(2)` where a CMap has operands or
operators, names the map `/Adobe-Identity-UCS` and ends with a single `end`.
The [parser case](../tests/specification/autocad_tests.blood) rejects
standard spellings mixed into that header.

For a paired CIDInit wrapper, the same option also accepts the exact
trailer `CMapName currendict /CMap defineresource pop end end` after
`endcmap`. The misspelling drops a single letter in the registration
step. The [short trailer case](../tests/specification/content.json)
maps byte 41 to Ω and preserves the original declaration span. The
[reference reader](../tests/differential/reference.py) agrees on the
mapping. The [parser tests](../tests/specification/producer_cmap_tests.blood)
also check strict rejection, nearby misspellings, extra tokens and an
unmapped byte. The reader never executes the wrapper. The mapping model
does not model producer spelling. Generated trailer mutations and the
browser exercise the parser instead.

In the original redistributable [example](../tests/specification/content.json)
`tounicode-legacy-wrapper`, the resource name is
`/-Library-Fonts-Demo Bold.ttf,000-UTF16`. The reader consumes 358 bytes and
maps `00 22` to Ω (U+03A9), matching [pypdf](../tests/differential/reference.py).
The declaration spans [272, 285). Code `00 23` remains unmapped and `22`
is outside the codespace.

### Supported syntax and limits

- The [grammar](../src/cmap_syntax.blood) accepts `begincmap` through `endcmap`, optionally inside the
  §9.10.3 example's paired CIDInit resource wrapper. It recognises inert declarations for CMapName,
  CMapType 2, WMode and CIDSystemInfo (inline or `dict dup begin` with Registry, Ordering and Supplement).
  It neither validates font metadata nor runs PostScript. Unknown definitions, procedures, CID mappings,
  inherited maps such as `/Base usecmap` and external resources are unsupported. The reader never loads them.
- Use one or more codespace blocks before the mappings. Section 9.7.6.2 compares each byte separately.
  Codes are one to four bytes. Ranges must have equal widths, ordered bounds and no common code or
  ambiguous prefix. A leading sentinel preserves width internally. Source ranges in `bfrange` must share
  all bytes except the last and be completely covered, even across adjacent codespaces.
- Use hex strings with PDF whitespace, zero-padding a final high nibble. Comments may separate tokens.
  By default the reader accepts unsigned decimal counts 1–100, exact block terminators and exactly one array item
  per code. Literal-string mappings and other PostScript spellings are outside this subset.
- Section 9.10.3 permits up to 512 destination bytes. Require a nonempty sequence of complete UTF-16BE
  scalars. Preserve NUL, U+FEFF, supplementary characters and combining sequences without normalization.
  For a sequential destination, only its final byte increases. Reject the entire map if that byte would
  exceed 255. This keeps surrogate pairing unchanged. A sequential interval stores one destination.
- Local resource policy caps input at 4 MiB, codespaces at 256, dictionary size operands at 100 by default and
  stored entries at 65,536 (one per singleton, sequential interval or explicit array element).
  Every stored scalar consumes at least four hex digits apart from a possible padded last digit per
  destination. Storage grows with actual input and entries. Parsing compares codespaces pairwise,
  checks each mapping against at most 256 spaces, then sorts the entries. Hits use binary search plus
  copying at most 256 scalars. Misses also check codespaces.
- Local strictness rejects duplicate or intersecting mappings, including identical definitions in
  separate blocks. Errors distinguish `Unsupported`, `Malformed` (syntax, count or cardinality),
  `Missing` (no codespace before a mapping or no mappings at completion), `Range`, `Overlap`,
  `Utf16`, `Overflow` and `Limit`. The reader stops on the first detected error.

## Indirect objects

Call [`visceral.resolver.resolve(file, index, id, reader, max_bytes)`](../src/resolver.blood) once per reference.
In the synthetic fragment below, the index maps object 29 to generation 4 at byte 9. Escapes denote real control bytes.

```text
%PDF-1.7\n29 4 obj\r\n-76 %endobj\nendobj\n
```

For `29 4 R` with `Numbers {}` and a 28-byte window, `Found` holds the checked identity, integer −76,
object range `[9,37)` and body range `[19,22)`. The next byte is the LF after the second `endobj`.
The first spelling is comment data. All offsets are absolute and exclusive at the right.
No cursor or partial value is returned on failure.

- **Identity.** Use `reference(object, generation.to_i64())` for a signed object number and a 16-bit generation.
  Object numbers must fit a positive signed 64-bit PDF integer. Generation numbers range from 0 to 65,535.
  Generation 65,535 cannot be reused in an in-use entry (§7.5.4). Header integers follow §7.3.3.
- **Index.** Supply a single `Entry`, a sparse `std.Map<u64, Entry>` or an `Index` implementation.
  Key by object number. Map the current xref row's object and generation to `Entry.id` and its target to
  `Free`, `InUse { offset }` or `Compressed { stream, index }`. Use the [document loader](document.md)
  to apply revisions and trailer size. The physical body reader returns `Unsupported` for a matching
  compressed entry. Use [resolver.load](indexed-objects.md#compressed-members) for these entries.
  The resolver checks local framing at the exact offset, with no forward search.
  It requires whitespace before a nonzero offset and assumes the caller established outer syntax there.
  Random access alone cannot rule out a convincing header embedded inside another object's data or a comment.
- **Undefined objects.** A missing row, free row or stale generation (such as `29 3 R`) yields
  `Null(Absent)`, `Null(Free)` or `Null(Stale)` without reading object bytes. Treat all three as PDF null (§7.3.9).
  A wrong row key, invalid fields, out-of-file offset for a matching reference, mismatched header, bad body or
  extra token before `endobj` fails. A real object whose body is null still has a source span.
- **Body.** Implement `BodyReader<T>` for one complete value. It receives a bounded slice starting at the first
  body token and returns the typed value and its byte length, excluding trailing whitespace and comments.
  Nested source offsets in that slice are relative to `body_start`. For streams the provider must parse the
  dictionary, resolve the encoded length under its own limits and validate through `endstream`.
  The resolver checks the returned extent and resumes outer scanning only there. It never searches for
  `endobj` in the payload. The bundled `Numbers` reader handles numeric objects only.
- **Bounds and traversal.** Each call makes one lookup and at most one body read. The window starts at the
  indexed offset and includes `endobj`, with one byte of lookaround per side for boundaries. A cut-off scan
  can return `Limit`. Reader errors, including truncation, propagate. Providers own their allocation and decode limits.
  Repeated calls are independent. Return references in the value unchanged, including parent links.
  A page walker can use the returned identity and spans directly. A caller following chains must bound hops
  and check both fields on the active path. A reference reused on another path can be legal.

The [concrete fragments](../tests/specification/resolver_tests.blood), [generated variants](../tests/fuzz/resolver_tests.blood)
and playground example are original synthetic data redistributable with Visceral.
[Independent pypdf checks](../tests/differential/reference.py) read both numeric headers and bodies and a stream
whose ten encoded bytes are `A endobj B`. These are file syntax fragments, outside the page instruction inventory.

## Classic cross-reference sections

[Blood reader](../src/xref.blood) · ISO 32000-1 §§7.5.4–7.5.6, §7.5.8.4 Table 19

1. Pass the original file bytes to `visceral.xref.read_latest(input, max_entries)`. It reads the last three lines backwards and requires the offset to name a section before `startxref`. There is no keyword search through payloads or fallback to an older revision. For an already known absolute offset, use `read_at(input, offset, max_entries)`. That call needs no footer.
2. Both return a pending section. Its `dictionary` is the absolute offset of the first `<` in `<<`. Give that position to a separate dictionary reader. `row_count` returns the provisional classic row count or `.None` for an indirect dictionary candidate. An indirect candidate requires a positive object number and a generation below 65535. The [document loader](document.md#cross-reference-streams) handles those candidates separately from the classic-only `finish` call.
3. Call `finish(input, move section, parsed)` with the **same bytes** and the dictionary reader's result. A trailer supplies the exclusive end after `>>` and the presence of a decoded top-level `/XRefStm` key. For the latest section, only whitespace and comments may intervene before the final footer. A hybrid trailer produces `UnsupportedHybrid`, a confirmed indirect cross-reference stream produces `UnsupportedStream`, and a wrong target or inconsistent extent produces `Malformed`. The reader never guesses dictionary keys by searching raw bytes. The tests supply dictionary facts explicitly.

A successful result contains the rows in physical order. Each has an absolute source position, object number, generation and either an in-use byte offset or the next free object number. The latter can exceed the file length. Numbering restarts at each subsection and duplicate object numbers in one section fail. Object 0, when present, must be free with generation 65535. Retired generations cannot be reused.

**Local policies.** Use LF, CR or CRLF for line breaks. Require separate unpadded `startxref`, unsigned decimal offset and `%%EOF` lines with at most one final line break. The xref line and subsection headers permit trailing spaces. For indirect stream candidates, reject an earlier percent sign on the same line. Without parsing the preceding object, it could start a comment that hides the header (§7.2.3). This conservative rule can also reject a percent sign inside earlier data on that line. Separate the two unsigned header numbers with a single space. Rows are exactly 20 bytes with SP CR, SP LF or CR LF endings. Require positive counts except for the single `0 0` header in an empty hybrid section (§7.5.8.4 example 2). Offsets of live objects must be positive and precede the section. Forward addresses require the [separate first-page reader](document.md#linearized-classic-tables). The strict section reader does no repair.

The [document profile](document.md#what-the-loader-checks) also accepts the latest
classic table after an isolated `endobj` on the same line. The strict model remains
unchanged. [Implementation checks](../tests/specification/document_tests.blood)
enumerate all 256 byte substitutions in each position of `endobj ` before `xref`.
A separate formal proof of the optional rule is pending.

After the last complete row, PDF whitespace and comments may precede the exact `trailer` token (§§7.2.2–3, 7.5.4–5). A CRLF is one line ending, so SP CR LF would make a 21-byte row. A further subsection must start immediately. The [one-row example](../tests/specification/xref_tests.blood) places an extra LF at byte 38. The row stays at byte 18, the dictionary moves to 47 and the footer to 61. [Strict pypdf](../tests/differential/reference.py) also reads the free entry and trailer.

Decimal values and exclusive object range ends must fit in `u64`. The caller chooses the total row budget per section. The reader checks remaining input by division before iterating and returns `Limit` on budget exhaustion. Storage grows with actual rows up to that limit, including a set for duplicate detection. Neither a large starting number nor a declared count reserves storage. Parsing is expected linear time in examined bytes.

**Resolution remains separate.** A section can be sparse or reordered. The [document loader](document.md) validates the header, dictionary and `/Size`, follows `/Prev` with cycle and aggregate resource limits, enforces coverage and prefers the newest row even when it marks an object free. Checking complete free chains, object headers, identity at a given address and payload boundaries requires other layers. No dictionary, stream or indirect object is decoded here.

**Examples.** In `hello.pdf`, the final suffix `startxref\n441\n%%EOF\n` identifies six rows and the dictionary starts at byte 578. In `hello-flate.pdf` the corresponding positions are 470 and 607. An [in-memory update](../tests/specification/xref_tests.blood) adds a literal with false footer lines, then a new catalog. The latest section at 730 lists objects 6 and 1 at 624 and 681. [pypdf 6.21.4](../tests/differential/reference.py) reports the same offsets after merging the older entries. It warns about the nonzero subsection start, which §7.5.6 permits for an update.

The suffix, fragments, benchmark and [generated inputs](../tests/fuzz/xref_tests.blood) are original synthetic exercises redistributable with Visceral. The generated cases vary padding bytes, address ranges, generations, free links, subsection count, order, lengths and line endings. A separate check replaces each byte of a free row by all 256 values. The [offline playground](../playground/README.md#inspect-bytes) displays the pending locations.

## Whole-document text compatibility

[Document applications](../src/document_text.blood) opt into the following local
recoveries. These are outside the strict grammar. The reader still validates
object boundaries and identities and reports missing text mappings.

* Under §§9.3.6 and 9.4.1–3, `extract_document` lets the first `Tr` in
  a new text object replace a clipping mode inherited at `BT` before
  any text show. Font selection and positioning can precede it.
  An explicit clipping selection or any show in a clipping mode, even
  an empty one, locks clipping until `ET`. A Form inherits the mode and leaves its
  caller unchanged. In the original [example](../tests/specification/inherited_clip_tests.blood)
  `BT /F 9 Tf 7 Tr (A) Tj ET BT /F 8 Tf 0 Tr (B) Tj ET`, the document
  reader retains bytes `41 42` from [16, 19) and [42, 45) and finishes at
  byte 51. Strict readers still reject the second `Tr` at byte 39 with
  `TextScope`. The [pypdf check](../tests/differential/reference.py)
  covers all ten operators and their operands. The [differential test](../tests/fuzz/inherited_clip_tests.blood) moves the second `Tr`
  before `BT` and compares the records and replacements with strict output.
* Under §9.10.3, `allow_codespace_only` permits a wrapped simple-font
  ToUnicode stream declaring the full one-byte range with no mapping
  blocks. Selecting an unused font can succeed. Every code lookup still
  returns unmapped unless the separate fallback rules provide evidence.
  The [strict parser](../tests/specification/empty_cmap_tests.blood) still requires mappings.
* Under §§7.3.9–10 and 9.7.5.3, Table 120, an embedded horizontal
  Encoding stream may use indirect Type, CMapName and WMode values.
  [Concrete tests](../tests/specification/encoding_stream_tests.blood)
  check aliases, escaped names, nulls and hop limits. Under §9.7.5.4
  and Adobe Technical Note 5014 §7, the same cases exercise decimal
  operands, signed bounds and literal names versus inheritance. They
  pair direct and indirect names with signed dictionary capacities and
  both forms of CIDSystemInfo, including signed zero and hexadecimal
  Registry and Ordering strings. Malformed hex fails before mapping. The
  [ToUnicode controls](../tests/specification/tounicode_tests.blood)
  check unsigned metadata independently. The
  program syntax lies outside the ToUnicode model. The model
  starts after lookup. These tests check the original code bytes and
  Unicode output separately from the CID assignments.
* Under §§7.3.8–10 and 7.4.4 the document profile resolves an indirect
  `/Filter` name or array for internal page and Form contents without separate
  non-null decode parameters. A top-level parameter reference resolving
  to null counts as omitted and shares the filter hop budget.
  In the [synthetic case](../tests/specification/indirect_filter_tests.blood)
  object 5 names object 6, which holds `/FlateDecode`. The eleven bytes
  `78 9c 2b 54 08 04 00 01 e7 00 e3` expand to `71 20 51` at output range
  [0, 3). The encoded span excludes the LF before `endstream`. Its cursor
  advances 21 bytes. A missing target must never expose the compressed input
  as plain content. Default decoding still reports an unresolved reference.
  [Composition checks](../tests/verification/README.md#indirect-content-filter-checks)
  cover the page budget and equivalence to a direct declaration.
* [Opening examples](../tests/specification/open_profile_tests.blood)
  cover an exact real version `1.0` (Annex F Table F.1), an empty
  [classic free head](document.md#what-the-loader-checks) one generation
  above the §7.5.4 limit and [sibling pages](page-tree.md) under §7.7.3.
  In the [original fixture](../fixtures/synthetic/repeated_leaf.blood),
  both positions return bytes `71 20 6e 20 51` at [442, 447) after an
  update. The newest trailer ends at 533. Strict pypdf 6.21.4 agrees on
  both page positions and contents. The page model and refinement cover
  the sibling option. The exact decimal version and malformed free head
  have concrete checks only, including all 4,608 single-byte substitutions
  of the head prefix. The strict section proof excludes the recovery.
* Under §§7.5.4 and 7.5.8 a live address must locate an object. In one
  classic table a generation-zero row at offset zero can stand for an absent
  object. In the [example](../tests/specification/index_compatibility_tests.blood),
  object 1 resolves at byte 9 and object 2 resolves as free. Complete initial
  compact streams may use a generation-zero head with zero placeholders.
  Validate each disjoint free chain and reject subsequent changes or reuse.
  Under Annex F and §7.5.8.4, the supported paired hybrid form uses a packed
  suffix with a visible supplement. [Saved revisions and reserved
  numbers](document.md#saved-indexes-and-reserved-numbers) have separate
  bounds and history checks. [Object collections](indexed-objects.md#compressed-members)
  validate the parent path without merging physical slot numbers. Check the real loader against the two-slot enumeration, exact offsets,
  history changes and [byte mutations](../tests/fuzz/index_compatibility_tests.blood).
* Under §§9.7.6.2 and 9.10.3, strict maps retain the 100-entry limit and
  last-byte rule. Simple fonts may supply one complete ascending byte table
  with 101–256 entries from zero. Composite fonts may use canonical scalar
  destinations in a wrapped full two-byte map. A numeric split into
  `00–FF` and `0100–FFFF` may represent the complete two-byte space
  when every key uses two bytes. Reject mixed widths and duplicate
  mappings. Reject intervals that cross
  surrogates or exceed U+10FFFF. [Examples](../tests/specification/producer_cmap_tests.blood)
  include 7F → U+017F and a supplementary destination U+1F643.
  [Model and refinement](../tests/verification/README.md#tounicode-refinement)
  cover the seven additional forms independently of font selection.
  A single two-byte numeric codespace interval can also be split into
  disjoint byte ranges under the declared limit. [Concrete and mutation
  cases](../tests/specification/tounicode_tests.blood) cover its endpoints.
* Under §14.6, a marked sequence should enclose complete graphics objects.
  The [Artifact exception](../tests/specification/artifact_clip_tests.blood)
  admits one leading graphics save before a clipping path ending in `W n`
  or `W* n`. It preserves the graphics stack and leaves the later restore
  to the ordinary reader. The marked-content model excludes this graphics
  interaction. A [differential test](../tests/fuzz/artifact_clip_tests.blood)
  moves the save before the mark and compares extracted records and ranges.
  A separate 120-program matrix checks the permitted shapes and strict rejection.
  The [MCID variant](../tests/specification/artifact_clip_tests.blood) requires
  an inline MCID-only property list. This check and the
  [invisible metadata exception](../tests/specification/marked_clip_tests.blood)
  ignore null values (§7.3.9). Concrete tests vary key order and additional
  properties because the marked-content model omits property trees and paint.
  Optional content (`/OC`) may also cross `BT` and `ET` with
  `allow_crossing_layers`, where §14.6.1 asks for separate nesting. Only the
  innermost run of `/OC` marks with named properties qualifies. Extraction ignores their visibility.
  The [AutoCAD cases](../tests/specification/autocad_tests.blood) keep the
  rejection for every other tag.
  A named `MP` marks one point without
  changing the scope stack. [Group 4 masks](page-text.md) use a separate
  inline-image framing check without decoding image pixels.
* Under §7.3.7 a dictionary must not repeat a key. With `allow_duplicate_keys`
  the numbered object keeps the last value and drops the earlier entry, as
  PDFium and MuPDF do. Members of object streams, trailers and inline property
  lists stay strict. [Generated dictionaries](../tests/fuzz/object_tests.blood)
  compare the tree with one written without the repetition.

### Document text formatting

The [document display API](../src/document_lines.blood) derives separators from
text positioning (§§9.3–9.4). It inserts LF on explicit line advances or a
horizontal baseline displacement of at least 60% of the larger text height.
A smaller line can clear its own full height before it clears that threshold.
A drop of at least the new line height plus a leftward reset of at least one
new em also starts a line. For two multi-code shows, a shared left margin
or measured centre within 0.2 new em can establish the reset. The row pass
keeps a smaller line starting at or left of the heading on its own baseline
when the drop reaches its height. An inline size change alone does not.
The formatter accumulates pure translations in the parent coordinate system and compares
positions within that system or equivalent vertical reflections of the same parent.
For upright text under sibling transforms `[s 0 0 -s X Y]` with equal positive
scale, express both origins in local units. At a common parent origin these
offsets are `(X/s, -Y/s)`. This preserves the measured glyph advances when
comparing independent text objects. A skew or different scale does not qualify.
Within one horizontal `TJ`, a net forward adjustment of at least 150 thousandths
of an em between two codes suggests a space. A leading or trailing adjustment
does not count. Adjacent explicit whitespace suppresses that space. This is a
display heuristic, since §9.4.3 defines displacement without assigning a character.

For horizontal Type 1, MMType1 and TrueType shows, the display API accepts
a direct or singly referenced `Widths` array matching the inclusive byte range
`FirstChar` through `LastChar` (§§9.6.2–4). Widths must be numeric and in
the conservative range 0–4000. A used zero or missing width, nonpositive
advance, raised text or unsupported transform disables word inference.
At an explicit origin within 10% of both text heights on the same baseline,
a gap of at least 0.2 of the larger horizontal em suggests a space.
The gap starts at the previous code's advance, including `Tc`, `Tw` for byte 32,
`Tz` and the text matrix scale (§9.4.4). A trailing `TJ` adjustment moves a
continuing show, but a new line matrix position discards it. Leading adjustments
move the first code at that position.

For the standard Latin Type 1 fonts (§9.6.2.2) with no descriptor or
width declarations, the display API uses [nominal advances](../src/standard_advances.blood)
with a validated WinAnsi encoding. Differences select the glyph width.
An unknown or multi-scalar override disables the metric for that code.
ToUnicode still determines the extracted text. For these substitute metrics,
short fragments within two em stay together except after a mapped list bullet,
on a measured return from a script, or when a separately positioned
multi-code object has at least half an em of clearance. That half-em rule also applies to explicit widths. Across text
objects a leftward reset over three em suggests a new line.
For a smaller, slightly raised single glyph, defer the space until the
previous output is known. A mapped U+2022 can trigger a space. For a
baseline return with a measured gap of at least 0.15 em a Latin letter or
digit can also qualify before two more letters. A superscript numeral such
as U+00B2 stays attached. Independent positive scales use common page
coordinates for this comparison.

For a [verified pdfTeX Type 3 subset](../src/ts1.blood), use the matched
glyph widths multiplied by the validated FontMatrix scale (§9.6.5).
The [spacing test](../tests/specification/ts1_tests.blood) checks gaps on
both sides of the threshold. No width is inferred from a glyph label.

For Type 0 fonts with Identity-H, the two source bytes give a big-endian CID
(§9.7.5.2). Only document display uses the single CIDFontType0 or CIDFontType2
descendant's explicit `W` entries (§9.7.4.3). A direct or singly referenced
array may mix `first [w ...]` and `first last w` in increasing, disjoint
CID order (0–65535). The same 0–4000 width bounds apply. Each constant range
occupies one entry. Lookup uses binary search. The page admits at most 65,536
parsed `W` nodes across fonts, including array nodes and malformed tables
that fit the remaining budget. Larger tables, ambiguous descendants and invalid
entries leave metrics unavailable without changing decoding. A declared `DW` can
fill an omitted CID only with the [document checks](page-text.md#document-reading-order)
for descendant identification. If present, `W` must be nonempty and valid. `Tw` never applies to two-byte codes (§9.3.3).

The original 63-byte [Identity-H example](../tests/specification/document_lines_tests.blood)
shows `00 20 01 20 ff ff` at 0, 7 and 16 pt. The first two advances are
5 and 7.505 pt. Only the first gap reaches 2 pt. Tagged output and pypdf
6.21.4 give `ABC`, while document display gives `A BC` with B at [2, 3).
The added space is a display choice. Neither code segmentation nor the
ToUnicode and Adobe collection checks change. Identity-V and RKSJ use no
CID widths for positioning.

A gap over one em with origins over three em apart suggests a tab, even
on slightly staggered baselines below the line-break threshold. Without
usable widths the previous tab heuristic estimates 0.75 em per shown code.
The original 68-byte example in the [positioning tests](../tests/specification/document_lines_tests.blood)
places A at 10, B at 15 and C at 24. At 10 pt the first two advances are 5
and 6.005. The result is `AB C` (also observed with pypdf 6.21.4), with code
bytes `41 42 43` and the final scalar span [3, 4). Malformed optional widths
leave the stream and decoding result available.
No inferred separator becomes part of the original code records. ActualText stays
indivisible and inserted scalars consume the output budget. Consecutive
replacements suppress inferred word and column gaps (§14.9.4). Preserve
explicit line advances in execution order even around zero-record scopes.
For a painted replacement, use the first painted show's position, skipping
empty strings and adjustment-only shows. Moving a `Td`, `TD` or `Tm` across
`BDC` leaves the result unchanged when the glyph positions are identical.
Keep a qualifying vertical line change even between replacements. Ignore
subsequent boundaries inside the same replacement. When a split Form
label and a baseline change both require a break at the same record,
emit a single LF and preserve all later advances. For example, after
an empty ActualText scope at the origin, showing `S` and `econd` at
(10, 70) in 10 pt text after a sibling Form showing `First` gives
`First\nSecond\nNext\nEnd` when `T*` precedes each of the last two words.

For a replacement without glyphs inside text, use the origin at `BDC`,
including the identity matrix at `BT` and inherited translations (§9.4.2,
Table 108). Compare it with the previous baseline using the same 60% rule.
It supplies a baseline for the next comparison even when the first move
was too small to insert a break. Use the font height at the opening of
the replacement even when the cursor continues from a previous show.
For example, a 20 pt replacement followed by 10 pt text needs a 12 pt
displacement for this break. The replacement contributes no glyph width. Empty strings
between shows preserve a continuing cursor for a leading `TJ` displacement.
An intervening trailing adjustment still disqualifies that inference.
A line advance (`T*` or either quote operator) resets the cursor just as
`Td` does. Even if a glyph-free replacement consumes the line break,
a leading adjustment cannot separate words until a code has been shown
at the new position.

The original redistributable `parallel-grids` example (§§9.4.2–3) in
[content.json](../tests/specification/content.json) consumes all 270 bytes
through the last `ET`. The shows supply `41 42 43 31 44 32 45 33 46 34 5a`.
The display result is `A\nC\t1\nE\t3\nB\nD\t2\nF\t4\nZ`. A 20-scalar
limit fails extraction. The code pool stays in paint order. pypdf checks
the instructions and literal bytes independently. The choice to finish
the left section first is a Visceral presentation rule. The companion cases
cover inset labels, separate leading, a sidebar, a compact grid and an
offset note. A missing measured gutter prevents the corresponding block move.

The original, redistributable `column-note` example in
[content.json](../tests/specification/content.json) ends after `ET` at byte
220. Under §§9.4.2–3 pypdf checks the instructions and the literal codes
`AABBCCDD.EEffgghhiijjkkllmmNO`. The
[document tests](../tests/specification/document_lines_tests.blood) expect
`AA\nBB\nCC\nDD.\nN\nO\nEE\nff\ngg\nhh\nii\njj\nkk\nll\nmm` on display.
Record 9 points at `(N)` at offset 195. A 42-scalar limit fails atomically.
Additional cases cover delayed insets, shared gaps, split headers,
footers, chart legends, Form matrices (§8.10) and whole replacement
ranges (§14.9.4). The [generated checks](../tests/fuzz/document_order_tests.blood)
vary the origin, gutter and note overlap and check each record against
the original byte. The finite page model and its implementation proof
do not infer author intent from continuous placement or punctuation.
The [browser test](../playground/test_browser.py) compares display order
with the original stream and its byte links.

The original, redistributable `running-matter` example
([§§9.4.2–4](../tests/specification/content.json)) consumes 143 bytes
through the final `ET`. pypdf verifies the operators and literal bytes
`37 45 6e 64 4f 6e 65 54 77 6f 53 69 78 54 65 6e 54 6f 70`.
The [document view](page-text.md#document-reading-order) emits
`Top\nOne\nTwo\nSix\nTen\nEnd\t7`, retaining the first displayed
record's source at byte 132 and the last at byte 21. A 24-scalar cap
rejects the result atomically. The [parser checks](../tests/specification/document_lines_tests.blood)
also cover paired reflections, reversed table fields, a declared CID
default advance (§9.7.4.3), whitespace replacements (§14.9.4) and
script spacing across scales (§8.3.3). [Generated cases](../tests/fuzz/document_order_tests.blood)
vary margins, leading, baseline and header presence. Intended reading
order and inferred spaces are display choices outside both the finite
page model and its implementation proof. The tests compare order,
scalar ranges, original bytes and the offsets of moved shows instead.

The original, redistributable `running-head` stream in
[content.json](../tests/specification/content.json) ends at offset 101
after `ET`. Under §§9.4.2–3 the literal bytes are
`42 6f 64 79 52 52 4c 4c 45 6e 64`. pypdf verifies operators and bytes.
The [document test](../tests/specification/document_lines_tests.blood)
expects `LL\tRR\nBody\nEnd` and the first record points to offset 66.
A limit of 13 scalars fails atomically. Additional cases exercise
title labels, script spacing, Form boundaries, rectangular clipping
(§8.5.4) and replacement spans (§14.9.4).
[Generated tests](../tests/fuzz/document_order_tests.blood) check
overlap, clip placement and record provenance. The finite page model
and its implementation proof do not establish a human reading order
or glyph ink bounds from floating-point placement.

The [linked zero-generation greeting](../tests/specification/compact_reader_tests.blood)
uses a complete initial `/W [1 4 1]` stream (§§7.5.4 and 7.5.8.3). Its
60 bytes start at 505. The head `00 00000009 00` reaches row 9. Both
rows 8 and 9 are six zero bytes. Strict loading rejects it. Compact
loading retains the stored generation and reads the greeting at
[144, 188). The [reference](../tests/differential/reference.py) checks
all three rows and page text. The document model and refinement cover
144 combinations of two free rows and an update, including cycles, a
link to a live object and a rewritten list. The two faults require
rejecting a changed link and accepting a valid inherited list.

The [Flate framing cases](../tests/specification/flate_eol_tests.blood)
cover §7.4.4 and RFC 1950 §2.2. A 20-byte stream ending in `01 e7`
yields `71 20 51` only under the [recovery policy](page-text.md#flate-recovery-for-document-text).
The complete Adler-32 is `01 e7 00 e3`. Default limits report truncation.
The 85-byte ToUnicode example has a 160-byte decoded limit and maps
`41` to `42`. A 159-byte budget fails. An independent zlib check and
generated prefix mutations exercise the recovery condition. The model
and implementation proofs do not cover damaged zlib trailers or the
external DEFLATE implementation.

The [empty Form](../tests/specification/empty_flate_form_tests.blood)
uses `48 89 03 00` at [426, 430) followed immediately by `endstream`
(§§7.3.8.1, 7.4.4.1 and 8.10). Two calls consume eight encoded bytes
and emit no bytes. The page still reads `AB`. Strict page inspection
reports truncation. The framing model and refinement cover both
separator policies and the two recovery options, with faults for
requiring a gap and skipping the adjacent case. DEFLATE itself is
outside the proof. [Boundary tests](../tests/specification/empty_flate_form_boundary_tests.blood)
and [generated cases](../tests/fuzz/empty_flate_form_tests.blood) check
invalid headers, payload changes, framing and the original limits.

The original, redistributable `late-margin` stream in
[content.json](../tests/specification/content.json) uses §§8.3.3 and
9.4.2–3. It ends at offset 186 after `Q`. The literals decode to sixteen
`57` bytes followed by `43 44 45 61 62 63 64 65`. pypdf checks the
operators and bytes. The [display test](../tests/specification/document_lines_tests.blood)
expects `a\nb\nc\nd\ne\nWWWWWWWW\nWWWWWWWW\nC\nD\nE`, with the first
record pointing to the original `(a)` at offset 135. A 32-scalar budget
fails without partial output. The [generated checks](../tests/fuzz/document_order_tests.blood)
vary scale, leading, origin and overlap and check each record against the
code pool. These tests cover the local visual policy. Neither the finite
page-text model nor its implementation proof establishes a reader’s
intended order from geometry.

The original redistributable `overlapping-passes` and `inset-passage`
streams (§§9.4.2–3) in [content.json](../tests/specification/content.json)
end at offsets 121 and 108 after the final `ET`. pypdf checks each
operator and literal byte. [Document reading order](page-text.md#document-reading-order)
gives `A\nB\nC\nD\nE` and `A\nB\nC\nConclusion`. The first stream keeps
code bytes `41 44 45 42 43` and the original source offset for B. An
eight-scalar budget fails. The [randomized test](../tests/fuzz/document_order_tests.blood)
varies leading and margins and moves the delayed lines into a separate
column to check that independent columns retain their order.

The original redistributable `delayed-columns`, `text-grid-columns` and
`delayed-section` streams (§§9.4.2–3) in [content.json](../tests/specification/content.json)
end at offsets 186, 311 and 206 after the last `ET`. Their display text is
`A\tx\nB\ty\nC\tz\nZ`, `A\tB\tC\na\tb\tc\nd\te\tf\ng\th\ti\nZ` and
`A\na\nb\nB\nc\nd\nZ`. The first code pool stays `41 42 43 5a 78 79 7a`.
A 12-scalar budget fails that extraction. pypdf checks every operator
and literal byte. The [reading-order policy](page-text.md#document-reading-order)
is local. Tests check the original source spans, a displaced value and
a late column following a footer. The [fuzz check](../tests/fuzz/document_order_tests.blood)
varies margins, row counts and leading. No proof of author intent is claimed.

The original redistributable `painted-panel` and `figure-caption` cases
(§§8.5, 9.4.2–3) consume 120 and 145 bytes through the final `ET`.
The first produces `A\nC\nB\nD` from codes `41 42 43 44`, with C still
linked to its original string. Six scalars cannot hold the result.
The second produces `D\nE\nA\nB\nC` from `41 42 43 44 45`.
pypdf checks the paths, operators and literal bytes. The inferred order
is a local display policy. Controls cover clipping, discarded paths,
compound paths and a full-width background. A [randomized check](../tests/fuzz/document_order_tests.blood)
varies positions, gutters and painting while checking the source spans.

No finite model establishes visual layout from these heuristics. [Concrete tests](../tests/specification/document_lines_tests.blood)
check equivalent transforms, different transforms, same-line split words, explicit
moves, replacement spans and cap exhaustion. The [CID width budget test](../tests/specification/cid_width_tests.blood)
checks a full-range entry, rejection at the remaining node limit and exhaustion.

## Unicode extraction

[Blood extraction](../src/extraction.blood) implements the mapping step in ISO 32000-1 §§9.4.3 and 9.10.2.
Call `visceral.extraction.extract(bytes, pieces, fonts, limits)` on validated text runs in the desired order.
Supply the following inputs.

- `bytes` is a pool of decoded string bytes. Keep it with the result to recover the original codes.
- Each `Piece` identifies a page, text object, run and resolved font. The IDs are opaque. Resolve names
  in their resource context before assigning IDs. Preserve that context across font and graphics state changes.
  `source` is a half-open byte range in the caller's content stream. Retain the stream identity with the run.
- Each `Code` span indexes exactly one code in the pool, including any leading zeros. The caller decodes string
  syntax and segments by font encoding (single bytes for simple fonts, the encoding CMap for composite fonts).
  Source spellings can be longer than codes, for example with hex or octal escapes. Reused pool spans are legal.
  Pass numeric `TJ` members as `Adjustment` and empty strings as `EmptyString`.
- Use the [page font provider](page-fonts.md) for embedded ToUnicode maps or implement
  `FontMap.lookup(font, code)` for complete code bytes. Supply a custom provider for additional
  simple-font or CID mappings, following §9.10.2 priority. Providers must return deterministic
  results and bound their own work and allocations. See the [WinAnsi provider](winansi.md) and the [optional ToUnicode check](../tests/integration/README.md).

Success consumes every piece. Each record preserves its input and indexes a half-open range of Unicode
**scalars** in the concatenated result. `Mapped` preserves the sequence exactly, even when empty.
`MissingMap` means no provider mapping for the font, `OutsideCodespace` a code outside the supplied map,
and `Unmapped` an in-range miss. These outcomes emit no text and processing continues. Adjustments and
empty strings have their own zero-length records. There is no fallback byte encoding or silent substitution.

Visceral's local limits apply per call. A batch over the piece cap fails first at index `limits.pieces`.
Otherwise errors identify the first offending piece (zero based), with no partial result. Each source span requires
`start < end`, with `start == end` also allowed for an empty string. Offsets may decrease between pieces.
The caller validates spans against the source. Code spans must be in bounds and 1–4 bytes. For mapped values the remaining scalar budget is
checked before rejecting surrogates or values above U+10FFFF. Choose caps appropriate to available memory.
The extractor uses linear time and space in pieces and emitted scalars, plus provider costs.

Only explicitly mapped spaces appear. Run, text object and page changes add no separators. This stage does
not sort, normalize, apply bidirectional reordering or replace marked content with `ActualText`. Spatial
reading order and inferred word or line breaks require a separate pass with text and graphics matrices,
glyph advances, writing mode, positioning adjustments and layout or structure information.

The original, redistributable [font-switch fragment](../tests/specification/content.json) uses decoded
strings `8140`, `217e` and `21`. With the [synthetic maps](../tests/specification/extraction_tests.blood),
`8140` yields 山, the adjustment yields nothing, and the two fonts map `21` to `fi` and 🚲 respectively.
The explicit space comes from `7e`. Five pieces yield `山fi 🚲` (UTF-8 `e5b1b1666920f09f9ab2`).
The [reference check](../tests/differential/reference.py) combines pypdf's operand bytes with independently
specified boundaries and UTF-16BE destinations decoded by Python.

## Reference checks

The [reference suite](../tests/differential/reference.py) checks 122 streams, including eleven decoded ToUnicode CMaps. 119 agree with pypdf 6.21.4. Three deliberately record differences, including [surrogate rows](#complete-bmp-identity-maps).

The [incremental greeting](document.md#reusing-object-numbers) checks §7.5.7.
Strict pypdf accepts either original free row for the compressed catalog or
its owner. Blood rejects both histories and accepts ordinary length reuse.

The original, redistributable `form-empty-clip` fragment ends at byte 25.
pypdf decodes two empty strings around the adjustment `-12`. The
[form tests](../tests/specification/form_empty_show_tests.blood) check the
caller’s replacement across that array and the return. The
[ordinary show cases](../tests/specification/empty_show_tests.blood) check
both quote operators, continuations and nonempty codes without a map.

The original, redistributable `packed-winansi` fragment replaces bytes [144,188) of
[`hello-packed.pdf`](../fixtures/synthetic/hello-packed.pdf) in memory. The compressed page
and cross-reference offsets stay intact. After `rg`, [Blood](../tests/specification/packed_tests.blood)
and pypdf read `<4180>` at decoded bytes [30,36) as `A€`.

In `unescaped-crlf`, the input contains X, an actual CRLF and Y inside parentheses. Section 7.3.4.2 requires `580a59`. pypdf produces `580d0a59`. Both byte sequences, the input, the clause and the library version are pinned. If either result changes, review the rule and update the test explicitly. The [model replay and Blood reader](../tests/specification/literal_tests.blood) check the ISO answer separately.

In `pipeline-nul-font`, the bytes `2f 23 34 45 31 00 31 20 54 66` place a NUL after `/#4E1`.
Section 7.2.2 table 1 classifies NUL as whitespace. The [Blood pipeline](../tests/specification/page_content_tests.blood)
returns the name bytes `4e 31` and integer 1 as separate operands of `Tf`. pypdf 6.21.4 returns
one name with bytes `4e 31 00 31` after the slash. This original, redistributable case reduces
a generated text array example to the font instruction that exposed the difference.

The `saved-matrices`, `quarter-turn`, `saved-parameters` and `quote-lines` fragments are original
synthetic programs redistributable with the tests. pypdf checks operator spelling, order and operands.
Scope, resource limits and rejection policy are checked in Blood.

The [document tests](document.md#initial-generation) also record a difference when a new object number in an update claims a nonzero generation. The loader rejects the update under §7.5.4 even if the new header and row agree.

The `numeric-objects` stream is a hand-written synthetic drawing fragment using the numeric spellings from §7.3.3 examples 1 and 2. It contains no copied PDF pages or assets and may be redistributed with the tests. The JSON comparison distinguishes `4.0` from `4`. The [Blood cases](../tests/specification/number_tests.blood) separately check precision and range beyond this example, all 256 possible bytes before and after `7`, and the two example formats that §7.3.3 excludes. [Generated cases](../tests/fuzz/number_tests.blood) vary the sign, decimal point and zero padding, append a forbidden suffix and probe both signed limits with 19 and 20 digits.

The [ISO table check](../tests/specification/iso_tables.py) reads the published decimal and hexadecimal columns and delimiter glyphs. The reference job compares these columns to the reviewed table values. The Blood job compares the exact data used by both native and VM tests to the same values. Run both with `make iso-tables PYTHON=.venv/bin/python`. The standard stays outside Git and CI artifacts.

The [Flate check](../tests/fuzz/exhaustive.py) runs the bounded stream reader and compares 52 positions × 256 replacement values × 65 output budgets against Python zlib. This includes replacements equal to the original byte. For valid streams it checks all output bytes and the exact budget error. For damaged streams a decoder may reach the limit before finding the damage. Such an input must still be rejected. This finite check complements the randomized VM test.

### Standard symbolic Type 1 fonts

The original, redistributable `standard-symbolic-type1` fragment is
`BT /S 9 Tf <4161B780> Tj /Z 9 Tf <4133D580> Tj ET`. The first string
at [11, 21) supplies bytes 41 61 B7 80 in hex to Symbol. The second at
[33, 43) supplies 41 33 D5 80 to ZapfDingbats. EOF is 49. With the
[option](page-text.md#standard-symbolic-type-1-fonts) enabled the result
is U+0391 U+03B1 U+2022 U+2721 U+2713 U+2192. Both 80 records remain
`Unmapped` with empty scalar spans. The default remains `MissingMap`.

The [reference](../tests/differential/reference.py) checks the instructions
and six values using pypdf 6.21.4 and FontTools 4.69.1. The pypdf codecs
supply U+0080 and U+F8D7 for the two misses. Neither D.5 nor D.6 assigns
octal 200. Both tables give `space` at octal 040, so the reader emits
U+0020 there. For Symbol hex 6D and A4 it follows the Adobe names `mu`
and `fraction`. The pypdf Symbol codec gives U+00A0, U+03BC and U+2215
for these three positions. The [table check](../tests/specification/symbolic.py)
compares each face's entire 256-code vector from the published octal
slots and glyph names with the results of both native page readers.

### Type 1 built-in encoding

The [original synthetic font](../fixtures/synthetic/type1_program.blood)
assigns 65 to Z and 66 to epsilon. In `BT /F 9 Tf (AB) Tj ET` the string at
[11,15) retains bytes 41 42 in hex and produces U+005A U+03B5. The final
cursor is 21. The reference checks these assignments independently using
pypdf. A repeated slot invalidates the entire table, leaving no partial result.

The original metadata variants reuse this stream and expected output.
A FontInfo line beginning with `% /Encoding StandardEncoding def` is a
PostScript comment through LF. It cannot replace the built-in array of
§9.6.6.2. pypdf 6.21.4 splits on the first `/Encoding` substring and returns
no slots. The [reference check](../tests/differential/reference.py) pins
that discrepancy and verifies both scalars after removing just the comment.
An active second declaration invalidates the entire map.

### LaTeX picture symbols

The [original, redistributable examples](../fixtures/synthetic/picture.blood)
use synthetic dictionaries and empty or opaque outlines. In both streams
the hex string occupies [11,25) and EOF is 31. The independent pypdf
check preserves the raw codes. FontTools checks the compact encoding,
charset and metadata, and the Unicode names identify the shapes under the
[local face and slot policy](page-text.md#latex-picture-symbols).

- `picture-lcircle` shows hex 00 01 02 03 60 70. Expect U+25DD, U+25DE,
  U+25DF, U+25DC, U+25CB and U+25CF, one scalar per glyph.
- `picture-line` shows hex 1B 36 2D 3F 00 40. Expect U+1F890 through
  U+1F893 in order, then two `Unmapped` records for the diagonal strokes.
  No shaft, direction change or composed shape is inferred.

### Type 1 FontFile declarations

The [original redistributable examples](../fixtures/synthetic/pfa.blood)
use only invented clear declarations and four opaque placeholder bytes.
Under §§9.6.6.2 and 9.9, validate the three segment lengths and the entire
header before using the encoding. Either compatibility setting applies only
when selected. In `BT /F 9 Tf (!) Tj ET` the string at [11,14) contains byte
21 hex. An adjacent counted LF or a descriptor without Type gives
`MissingMap` in strict mode. With the applicable option, the declared slot
yields U+005A and the cursor ends at 20. The indirect example resolves
all three lengths. A second declaration invalidates the entire map.

The literal StandardEncoding declaration reuses `<2760AE80>` at [11,21)
with EOF 27. Annex D.2 and FontTools give U+2019, U+2018, U+FB01 and
an undefined slot. The [symbol policy](page-text.md#tex-symbol-fonts)
uses additional face evidence beyond §9.10.2. In `pfa-bbding` the string
`<0C1D21>` at [11,19) yields U+2709, U+2711, U+2713 and EOF 25.
In `pfa-marvo`, `(Tbj)` at [11,16) contains hex 54 62 6A and yields
U+260E, U+270D, U+2622 with EOF 22. The [reference runner](../tests/differential/reference.py)
checks the raw operands with pypdf and all 24 symbol assignments against
independent transcriptions. For `Letter`, TeX4ht reports U+2709 and
LaTeXML U+1F582. Neither value is selected.

### Type1C PSTricks

The original, redistributable `type1c-dots` case uses
`BT /F 9 Tf <62> Tj ET`. Both APIs finish at byte 21. Code 98 at
[11,15) remains unmapped unless the [PSTricks option](page-text.md#pstricks-bullet)
and both declarations agree. Then the reader emits U+2022 from Type 1
Differences. [FontTools](../tests/differential/reference.py) checks the
custom encoding and face names. The Adobe list supplies lowercase
`bullet`, while the PSTricks vector supplies the uppercase alias.

### Type1C subset

The original, redistributable `type1c-subset` case shows
`BT /F 9 Tf <41424344> Tj ET`. The token at [11,21) supplies four
bytes. Both readers finish at byte 27. [FontTools and pypdf](../tests/differential/reference.py)
confirm that ABCDEF+Sample names Sample as the original font and assigns
Z, epsilon and C through a custom range. The readers emit U+005A, U+03B5
and U+0043. Code 44 has no assignment and retains MissingMap.
A conflicting original name invalidates the [program map](page-text.md#type1c).
PDF Differences still replace individual assignments.

### BookMaster pointer

The original, redistributable `type1c-bookmaster` example shows
`BT /F 9 Tf <02> Tj ET`. The token at [11,15) contains one byte 02.
Both page APIs emit U+25BA, retain the Differences provenance and
finish at byte 21. The [synthetic font](../fixtures/synthetic/cff.blood)
has two empty outlines. [FontTools and pypdf](../tests/differential/reference.py)
check the charset, both CFF names, the unassigned built-in code, raw
instructions and the IBM table's triagrt alias. The IBM name itself is
absent from pypdf's Adobe dictionary. Without the [required evidence](page-text.md#bookmaster-pointer)
the override stays unmapped. The strict page APIs preserve ToUnicode misses.

The [document case](../tests/specification/cff_tests.blood) shows
`BT /F 9 Tf <020301010405> Tj ET`. With gap recovery enabled the declared
02 emits X. The in-range miss 03 and both outside bytes 01 each emit ►
with Differences provenance. The suffix at 04 and absent assignment at 05
stay outside. The token ends at 25 and the stream ends at 31.
The same tests cover a Type1C manfnt subset with `<7f7e>` (only 7F
emits U+2621) and Type 1 `<121314>` (only 12 emits U+2003).
[FontTools and Unicode](../tests/differential/reference.py) check
the hand-written CFF assignment and character identities.

### Reencoded Type1C examples

The [original synthetic programs](../fixtures/synthetic/cff_reencoded.blood)
and [MathTime test programs](../tests/specification/mathtime_cff_tests.blood)
contain only empty Type 2 outlines and are redistributable with Visceral.
The [reference runner](../tests/differential/reference.py) pins all six
instruction streams and checks the static programs with FontTools.
The fonts’ private glyph spellings have no general Adobe Glyph List
mapping. The [reviewed face evidence](page-text.md#reencoded-type1c-glyphs)
determines the document output. Ordinary and tagged extraction keep their
unresolved records and any declared ToUnicode hit.

For `BT /F 9 Tf <…> Tj ET`, the hex string starts at decoded byte 11.
The table gives exclusive offsets. Unknown names still shadow the base.

| Bytes | Token end | Stream end | Document result |
| --- | --- | --- | --- |
| 1D 1E 1F 20 | 21 | 27 | Calibri and bold expand 1D to tt. Italic expands 1E to ti and 1F to tti. Other bytes stay unmapped. |
| 1D 1E 1F | 19 | 25 | SymbolMT emits ° for 1D. Leading zero and suffix variants stay unmapped. |
| 1F 20 | 17 | 23 | Latin Modern emits ⏐ for 1F. The suffixed name stays unmapped. |
| 03 04 | 17 | 23 | MTEX emits ⏐ for 03. The suffixed name stays unmapped. |
| 08 09 0A | 19 | 25 | RMTMI keeps the declared X, fills 09 with ∆ from Differences and leaves 0A unmapped. |

The stack uses `BT /F 1 Tf 10 0 0 10 5 50 Tm <1C> Tj 0 -.6 Td <1C> Tj 0 -.6 Td <1C> Tj ET`.
The first code at [29,33) owns ‖, the next two own empty spans and the
cursor stops at 73. The six-unit drops are 0.6 em each. Horizontal shift,
unequal scales, a misplaced native slot or crossing ActualText blocks
assembly. The [matrix](../tests/specification/cff_evidence_tests.blood)
crosses two spellings, two charset entries, both alias and sequence
settings and scalar budgets 0–3. A confirmed tti needs all three scalars.
The private name meanings require external font and visual evidence.
The finite checks exercise acceptance and refusal without claiming a
proof of outline semantics or arbitrary CFF programs.

### Type1C symbols

The two [original, redistributable CFFs](../fixtures/synthetic/cff.blood)
use empty outlines and a format 0 Encoding with one supplement. Both
`BT /F 9 Tf <0c320e> Tj ET` and `BT /F 9 Tf <2b332c> Tj ET` finish at
byte 25. The tokens span [11,19). The CMEX10 bytes 0C 32 0E give
U+23D0 U+23A1. The Dingbats bytes 2B 33 2C give U+261E U+2713.
Both third codes select the first glyph again at an unsupported slot.
Both APIs retain that byte with an `Unmapped` record and no scalar.

[FontTools](../tests/differential/reference.py) verifies the Top DICT
strings, names and all three assignments, including the repeated glyph.
pypdf confirms `vextendsingle` and FontTools in ZapfDingbats mode
confirms the two D.6 symbols. For `bracketlefttp`, FontTools returns
the historical U+F8EE. The [CMEX10 component rule](page-text.md#type1c-symbols)
uses the Unicode bracket piece from TeX-MEX-0 and Apple Symbol.
Changing the version, flags, tag or code removes this additional evidence.

### Type1C range

The [original, redistributable font](../fixtures/synthetic/cff.blood) assigns
codes 65–67 to SIDs 59, 391 and 36. The first custom string is `epsilon`.
In `BT /F 9 Tf (ABC) Tj ET` the token at [11,16) retains hex 41 42 43.
Both page APIs emit U+005A U+03B5 U+0043 and finish at byte 22.
[FontTools and pypdf](../tests/differential/reference.py) independently
check the encoding, names, scalars and raw instructions. An invalid
encoding drops the whole program map. A valid PDF Differences assignment
still shadows the corresponding slot. [Fuzz tests](../tests/fuzz/cff_tests.blood)
vary codes, collisions, offsets and truncation.

The `type1c-winansi` variant reuses that program and adds an explicit
WinAnsi encoding to a symbolic font. In `BT /F 9 Tf (ABCD) Tj ET` the bytes
41 42 43 44 span [11,17) and the final cursor is 23. Strict selection
rejects the font. With [confirmation enabled](page-text.md#type1c),
FontTools gives Z, epsilon, C and .notdef, while pypdf WinAnsi gives
A, B, C and D. Only code 43 hex emits U+0043. The other three records
retain their bytes with a missing map. This conservative agreement rule
is a local policy under §§9.6.6.2, 9.8.2 and 9.10.2.

The original `type1c-zero` variant uses `BT /F 9 Tf <0042> Tj ET` with
bytes 00 42 at [11,17) and final cursor 23. The format 0 list
`00 02 00 42` assigns code zero to GID 1. Its charset starts with SID 166
(`minus`). FontTools 4.69.1 confirms that name but returns `.notdef` for
code zero. [Technical Note 5176](https://adobe-type-tools.github.io/font-tech-notes/pdfs/5176.CFF.pdf)
§§11–12 reserve GID zero and expressly permit codes 0–255. Blood therefore
emits U+2212 U+03B5. The reference test pins the disagreement.

### Simple-font ToUnicode gaps

The original [document example](../tests/specification/document_gap_tests.blood)
shows bytes `02 41 03 04 42 43 44` in a hex string at [11,27). The only
declared code is 41, mapped to Z. The document reader uses explicit names
for 02, 03 and 04, giving `⟨Z⟩␣` (U+27E8 U+005A U+27E9 U+2423).
The declared Z takes precedence over /X. An inherited base, an unknown
name and a suffixed name leave the final three codes outside the range.
The [reference check](../tests/differential/reference.py) reads the two
tables separately. The [finite model](../tests/verification/README.md#page-text-refinement)
checks declared hits, named gaps and output limits in both modes.

The original, redistributable `simple-map-gap` example
`BT /F 9 Tf <41424344> Tj ET` ends at byte 27. Token [11,21) contains
hex 41 42 43 44. In a Type 1 Helvetica font the declared range is 41–43,
with only 41 mapped to U+0066 U+0069. Explicit WinAnsi has Differences
`[65/X/asteriskmath]`. The [reference test](../tests/differential/reference.py)
uses pypdf to check both tables independently. The primary yields `fi`
and the encoding alone yields `X∗CD`.

With [gap fallback](page-text.md#tounicode-gaps), both APIs keep the
declared sequence, add U+2217 from Differences and U+0043 from WinAnsi,
and report 44 outside the codespace. By default both middle codes remain
unmapped. Malformed primary maps still fail selection. [Generated
cases](../tests/fuzz/page_text_tests.blood) vary the declared hits, gaps,
overrides and option.

### Document font marks

[Original redistributable examples](../fixtures/synthetic/font_marks.blood)
exercise [document-only font evidence](page-text.md#document-font-marks).
No PDF or third-party font binary is included. The hand-built CFF reverses
CID order and the image mask is constructed from line equations.

| Case | String span | Bytes | End | Document result |
| --- | --- | --- | --- | --- |
| `cid-font-marks` | [11,25) | `00 72 00 01 00 72` | 31 | • • |
| `cff-private-latin` | [11,19) | `41 42 43 44 45 46` | 25 | • Ea followed by two unmapped records |
| `type3-envelope` | [11,17) | `00 00` | 23 | ✉✉ |

pypdf checks the raw shows. FontTools independently verifies the CFF charset,
blank advance and circle bounds. The Adobe Glyph List gives no scalar for
the four private names. The finite page model cannot establish glyph identity
from outlines. Test every truncated CID program, conflicting descriptors,
stream budgets and a flipped mask sample against the actual reader instead.

### Type 3 document evidence

The [three synthetic pages](../fixtures/synthetic/type3_evidence.blood)
exercise [document-only font evidence](page-text.md#type-3-document-evidence).
The [reference](../tests/differential/reference.py) checks the input bytes,
cursor ends and the encoding alone with pypdf 6.21.4.

| Example | String span | Bytes | End | Encoding alone | Document result |
| --- | --- | --- | --- | --- | --- |
| `type3-named-gap` | [11,17) | `00 01` | 23 | −1 | X1. The CMap’s X wins and only 01 uses /one. |
| `type3-outlines` | [11,19) | `01 00 01` | 25 | U+0017 U+0003 U+0017 | `4 4` after two matching vector programs. |
| `type3-image-mask` | [12,15) | `31` | 21 | `/x31` | 𝟙 after a matching one-bit mask. |

Numeric labels alone establish no Unicode identity under §9.6.5.
The page model checks strict selection and codespace priority but cannot
derive a drawing’s meaning from a finite label alphabet. As an alternative,
regenerate the outline signatures independently from the named face and
compare the rendered source glyphs with the [published drawings](page-text.md#type-3-document-evidence).
The [real parser controls](../tests/specification/type3_boundary_tests.blood)
cover changed vector coordinates, mask bit flips, sibling and repeated
codes, ignored aliases, ActualText, disabled recovery, and byte and scalar
budgets. The [browser test](../playground/test_browser.py) checks the
strict source links and full-document results, including compressed
versions of the programs.

### Document font evidence

The synthetic [Identity-H example](../tests/specification/document_font_evidence_tests.blood)
contains a wrapped codespace and no mapping blocks. The string at
[11,25) holds bytes `00 03 00 02 00 01`. Embedded Unicode formats 4 and
12 agree on π and A. GID 1 remains unmapped. The stream ends at 31.
The [space-only control](../tests/specification/document_extension_tests.blood)
preserves an explicit space. A permuted GID map blocks recovery.
[Generated checksum mutations](../tests/specification/document_font_evidence_tests.blood)
and [font and trailer boundaries](../tests/specification/document_resource_boundary_tests.blood)
exercise the failure policy. An [empty Form](../tests/specification/document_resource_tests.blood)
with a verified empty block contributes no text and does not discard
neighboring content.

The [document rules](page-text.md#embedded-identity-fonts-in-document-text)
use a narrow subset of the OpenType [cmap](https://learn.microsoft.com/en-us/typography/opentype/spec/cmap)
and [glyf](https://learn.microsoft.com/en-us/typography/opentype/spec/glyf)
tables. Synthetic programs contain no publisher outlines. The page
refinement checks source and mapping behavior in its existing finite
domain. It does not establish the visual identity of a glyph, the
intended meaning of a mathematical mark or damaged-stream integrity.
Use independent table inspection, visual comparison of source marks,
mutated metadata and the real parser tests for these cases.

### Embedded program gaps

In the original redistributable [`embedded-program-gap` example](../fixtures/synthetic/program_gaps.blood),
`BT /F 9 Tf <41424243> Tj ET` ends at byte 27. The string at [11,21)
contains hex 41 42 42 43. Both Type 1 programs assign Z to 41 and
epsilon to 42. The Type1C range also assigns C to 43.
[FontTools and pypdf](../tests/differential/reference.py) check the two
encodings and the primary map independently.

The declared range is 41–42. Only 41 has a ToUnicode entry, U+0066
U+0069. Strict extraction emits `fi` with two unmapped records. With
[gap recovery](page-text.md#tounicode-gaps), both readers emit `fiεε`.
Each 42 contributes one U+03B5. Code 43 stays outside. Missing or invalid
program evidence leaves 42 unmapped. A malformed primary map still fails
selection. [Generated cases](../tests/fuzz/page_text_tests.blood) vary
the first code, aliases, PDF overrides, program assignments and budget.

### Type 1 math names

Under §§9.6.6 and 9.10.2 the original, redistributable test stream
`BT /F 9 Tf (ABCDEFG) Tj ET` ends at byte 26. The seven bytes at the string
token [11,20) use a Differences run starting at 65. Both page readers return
`∗⟨ε⟩〈〉ε` with a final U+03B5 for `epsilon.alt`. The
[reference test](../tests/differential/reference.py) checks the six named
values against pypdf. The existing model covers override precedence and
unknown names. The additional table is stateless, so a [separate exhaustive
check](../tests/specification/differences_tests.blood) passes all 81 new names
through the parser at codes 175–255 and compares against literal Unicode text.

### Adobe glyph sequences

The original, redistributable `adobe-glyph-sequences` example uses
`BT /F 9 Tf <414243444546> Tj ET`. The string spans [11,25), contains
bytes 41 42 43 44 45 46 in hex and the stream ends at byte 31. Its
Type 1 Differences array is `[65/f_f/f#5Fi/f_f_i#2Eliga/fi/f_unknown/f_f_l]`
over WinAnsi. With the [sequence option](page-text.md#adobe-glyph-sequences)
the six records produce `ff`, `fi`, `ffi`, U+FB01, an unmapped code and
`ffl`. The scalar endpoints are 2, 4, 7, 8, 8 and 11. By default only
U+FB01 maps. A short scalar budget fails at the first expansion that
does not fit, without returning partial text.

The [reference check](../tests/differential/reference.py) uses pypdf for
the code bytes and name escapes, then FontTools for the Adobe mapping.
FontTools yields `f` for `f_unknown` under Adobe's empty-component rule.
Visceral requires every component to resolve so incomplete mappings stay
visible. The [generated tests](../tests/fuzz/differences_tests.blood)
vary the byte, escapes, suffix, API, option and scalar budget.

For a public TeX example, the PDF with SHA-256
`7e3fd3cc6fcce52c92b13f7ae4384b621b56a2954b261131b6b24a0403f629c9`
uses font object 149 on page 1. Code 1B hex selects `f_i` with no
ToUnicode map. Showing that byte alone with the same font dictionary
produced U+FB01 in PyMuPDF 1.26.7 and U+001B in pypdfium2 5.16.1.
The option follows Adobe's component rule and FontTools 4.69.1, yielding
U+0066 U+0069. The text corpus compares the original strings without
ligature normalization.

### Adobe glyph names

The original, redistributable `type1-adobe-glyphs` stream
`BT /F 9 Tf (ABCDEF) Tj ET` ends at byte 25. The string at [11,19)
contains hex 41 42 43 44 45 46. Starting at code 65,
`/Aogonek /afii10017#2Ealt.2 /ahiragana /Delta.alt /angbracketleft.foo /.notdef`
yields U+0104 U+0410 U+3042 U+2206 U+27E8 and one unmapped record.
Both page APIs retain all six codes. The [reference](../tests/differential/reference.py)
checks the raw instructions, the five base names and all 4,281 original
[Adobe rows](../src/adobe_glyph_list.blood) against pypdf. The
[Adobe notice](adobe-glyph-list.md) applies to the data.

The [page model](../tests/verification/README.md#page-text-refinement) checks
override precedence and the scalar cap with `afii10017.alt`. The table itself
has no persistent state. A [linear oracle](../tests/specification/adobe_glyph_tests.blood)
checks the generic lookup for each name both bare and suffixed. It expects
3,976 single-scalar assignments and excludes 81 sequences, 192 private-use
assignments and 32 controls. [Generated cases](../tests/fuzz/differences_tests.blood)
vary suffixes, escapes, unknown names, order, overlap and overflow.

### CMEX math names

The original, redistributable `type1-cmex` example assigns slots 87–90
to `parenleftbigg`, `summationdisplay`, `uniontext` and `parenrightbigg`.
In `BT /F 9 Tf (WXYZ) Tj ET`, the token at [11,17) contains hex
57 58 59 5A. Both page APIs emit U+0028 U+2211 U+22C3 U+0029 and
finish at byte 23. [pypdf](../tests/differential/reference.py) checks
the raw instructions, program slots and all four scalars. These
[additional names](page-text.md#type-1-differences) are a local extension
to the glyph list. An unknown override still shadows its base, and a
ToUnicode gap gives no scalar by default. The [generated cases](../tests/fuzz/differences_tests.blood)
check spelled and escaped names, suffixes, case and near misses.

### CMEX delimiter components

The original, redistributable `type1-components` example assigns
`parenlefttp`, `parenleftex`, `parenleftbt` and `braceex` to decimal 65–68.
In `BT /F 9 Tf (ABCD) Tj ET`, the string at [11,17) contains hex 41 42 43 44.
Both page APIs must end at byte 23 and emit U+239B U+239C U+239D U+23AA,
one scalar and one record per code. The [reference](../tests/differential/reference.py)
agrees on raw bytes and slots but returns Adobe private-use U+F8EB U+F8EC
U+F8ED U+F8F4. The [component mapping](page-text.md#type-1-differences)
uses the corresponding standard Unicode pieces. An unsupported name remains
unmapped even over a known base. A ToUnicode gap stays a gap by default.

### TeX slot pairs

The synthetic `type1-tex-slots` stream `BT /F 9 Tf <0C1120313F74> Tj ET`
ends at byte 31. The [program](../tests/specification/type1_program_tests.blood)
assigns vextendsingle, dotlessj, suppress, oneoldstyle, arrowvertex and
radicalbt to the six bytes at [11,25). Both page readers give U+23D0,
U+0237, U+0337, U+0031, U+23D0 and U+23B7 in order under §§9.6.6.2
and 9.10.2 and the [local slot table](page-text.md#type-1-differences).
[pypdf](../tests/differential/reference.py) confirms the bytes and first
extension. It omits suppress, uses three private values and gives a whole
root for the last byte. Other slots and suffixed variants stay unmapped.
The [model and refinement](../tests/verification/README.md#page-text-refinement)
cover a mismatched slot and loss of an overlay. The
[table check](../tests/specification/adobe_glyph_tests.blood) covers all 17
pairs, the generic policy and adjacent codes.

### TeX math slots

The original `type1-ts1-signs` stream is `BT /F 9 Tf <939495> Tj ET`.
The string at [11,19) supplies bytes 93, 94 and 95 hex. The stream ends
at 25. An in-range [gap lookup](page-text.md#tounicode-gaps) supplies
℞ and ⸘ around a declared X. The strict result is X with two misses.
The [test](../tests/specification/program_gap_tests.blood) retains a
separate record and source for each assignment.

The original, redistributable `type1-math-slots` example shows
`BT /F 9 Tf <783F797E7FC47C> Tj ET`. Both readers finish at byte 33.
The string at [11,27) contains hex 78 3F 79 7E 7F C4 7C. The synthetic
Type 1 program assigns `arrowtp`, `arrowvertex`, `arrowbt`, `arrowdbltp`,
`arrowdblbt` twice and `dotlessj`. The seven records yield U+2191 U+23D0
U+2193 U+21D1 U+21D3 U+21D3 U+1D6A5. Each retains its own byte index.
The [pypdf check](../tests/differential/reference.py) agrees on the arrows
but gives U+F8E6 for the extension and U+F6BE for dotless j. The
[TeX assignments](page-text.md#tex-math-slots) supply standard values.
Only the exact name and code qualify. Unknown overrides stay unmapped.
The [gap test](../tests/specification/program_gap_tests.blood) preserves
a declared X at 78 and rejects 7E outside the codespace even with recovery enabled.

### Assembled TeX symbols

The [synthetic fonts](../fixtures/synthetic/page_text.blood) supply
exact Type 1 names and widths. In `BT /S 10 Tf <3721> Tj ET` the
token at [12,18) contains bytes 37 and 21 hex. At byte 24 the document
reader has emitted U+21A6. The first record owns [0,1) and the second
owns [1,1). Tagged extraction leaves the bar unmapped and emits U+2192.
A declared X for 37 gives X followed by U+2192 in both modes.

In the [split example](../tests/specification/content.json), `1 Tw 1 Tc
(7) Tj [100] TJ (!) Tj` paints the same pair at 10 pt. Neither code is
32. The one-point advance after the zero-width bar is cancelled by the
adjustment. Both glyphs start at (30, 50). The decoded name at the end
of an indirect chain is CMSY10. A remaining gap of 0.01 em leaves the
bar unmapped. The model checks the resulting shapes. It omits indirect
name resolution, segmentation and continuous placement, which the
[examples](../tests/specification/document_gap_tests.blood) and
[generated shows](../tests/fuzz/mapsto_tests.blood) exercise separately.

The [scale and stack examples](../tests/specification/content.json)
check rounding at nonzero origins. At 10 pt, `33 Tz` and `100 Tz` with
a 0.33 horizontal text matrix both give a 3.3 pt horizontal em. The
bar and shaft at (20, 50) yield ↦. A 0.34 matrix leaves the bar
unmapped. Two CMEX10 slot 13 pieces at y=50 and y=43.9 yield ‖.
A 6.10001 pt drop exceeds the inclusive 0.61 em limit. The reference
computes both ratios from pypdf operands using rational arithmetic.
The [generated tests](../tests/fuzz/mapsto_tests.blood) vary origins,
scales and both endpoints outside the finite model.

At size 10 the [document tests](../tests/specification/document_gap_tests.blood)
also join three 0D pieces six units apart into U+2016. Adjacent 0D
bytes on one baseline stay unresolved. The sequence 7A 7D 7C 7B
forms a top brace. A bottom brace requires 7C 7B 7A 7D.
The [reference check](../tests/differential/reference.py) verifies
the source bytes, positioning instructions and Unicode names.
[Display rules](page-text.md#assembled-tex-symbols) govern composition.

The [radical example](../tests/specification/document_font_evidence_tests.blood)
has four shows with bytes `76 75 75 74`. At size 10 the drops are 5.6,
6 and 6. The top at [13,16) owns U+221A. The remaining three records
keep [1,1). A missing bottom or an explicit mapping of a component
prevents the join. The [browser test](../playground/test_browser.py)
checks the displayed root and all four source links.

### TeX relations and marks

The original, redistributable `type1-tex-relations` example shows
`BT /F 9 Tf <611B7F0A17BE37> Tj ET`. Its token at [11,27) contains
hex 61 1B 7F 0A 17 BE 37. The Type 1 program assigns `turnstileright`,
`simequal`, `tie`, `harpoonleftright`, `cwm`, `arrowhorizex` and `mapsto`.
Both readers finish at byte 33 with U+22A3 U+2245 U+0361 U+21CC U+200C
U+23AF. The last record is `Unmapped` with scalar range [6,6). It still
counts as a miss. An unsupported override shadows its base.

The [pypdf check](../tests/differential/reference.py) confirms the bytes.
Version 6.21.4 gives U+22A2, no assignment, U+2040, U+21CB, U+200B,
U+F8E7 and U+21A6. The [source encodings](page-text.md#additional-tex-pairs)
resolve these differences. The proof checks four representative codes
through Differences. The other assignments and the embedded program
are covered by concrete tests.

### TeX and Unicode glyph names

In the original synthetic `type1-tex-symbols` case, `BT /F 9 Tf (KLMN) Tj ET`
ends at byte 23. The string at [11,17) has bytes 4B 4C 4D 4E. The program
assigns `planckover2pi1`, `lessmuch`, `similarequal` and `circleminus`.
Both readers and [pypdf](../tests/differential/reference.py) give
U+210F U+226A U+2243 U+2296. An unknown override remains unmapped.
The model and implementation check code 75 against plain h and a missing
output respectively. The other 154 additions have exhaustive table tests.

The original, redistributable `type1-tex-glyphs` stream
`BT /F 9 Tf (ABCDE) Tj ET` ends at byte 24. The string at [11,18) contains
hex 41 42 43 44 45. The [embedded slots](../tests/specification/type1_program_tests.blood)
name `visiblespace`, `prime.alt`, `circlecopyrt`, `negationslash` and `primeX`.
Both APIs retain the five codes, emit U+2423 U+2032 U+20DD U+0338 and
leave the last slot unmapped. An invalid declaration rejects the entire map.
The [pypdf check](../tests/differential/reference.py) confirms the raw bytes,
slots and first two base assignments. pypdf 6.21.4 uses U+00A9 and U+2044
for the next two. We use the combining marks explicitly assigned by
[pdfTeX](page-text.md#type-1-differences).

The [page relation](../tests/verification/README.md#page-text-refinement)
checks two TeX assignments, an excluded sequence and an Adobe production
name. The lookup has no independent persistent state. The
[table test](../tests/specification/adobe_glyph_tests.blood) checks all 204
additional names bare, suffixed and with an extra letter.
[Generated programs](../tests/fuzz/type1_program_tests.blood) vary dictionary
sizes, matrix operands and valid and unsupported names. The proof assumes
the indicated header shapes and does not cover arbitrary PostScript.

### Private TeX program slots

In `BT /F 9 Tf <7F7E80> Tj ET`, pypdf confirms bytes 7F 7E 80 at
[11,19) and EOF is 25. The [manfnt program](page-text.md#tex-manual-and-mathematical-symbols)
maps 7F to U+2621. Its reflected 7E remains Unmapped and absent 80 is
MissingMap. With the same framing, wasy10 `<123680>` gives U+21AF,
U+2720 and MissingMap. LASY10 `<323A80>` gives U+25A1, Unmapped and
MissingMap. Both readers keep all three code records. The
[reference check](../tests/differential/reference.py) compares the
independently identified slots and confirms the default Adobe Glyph
List supplies no Unicode for these private names.

## Adding a concrete case

For each new fixture, document its origin and redistribution rights. For a parser change, follow the [feature development workflow](feature-development.md).

Edit [content.json](../tests/specification/content.json). Give each case a unique ID, a clause number, a stream fragment and the expected instruction sequence. Register its ID, clause and raw input in `REQUIRED_CASES` in the reference runner so deleting or replacing an example fails CI. Fragments can isolate one operator without the surrounding page state. The formal operator model separately checks where instructions are legal.

For ToUnicode streams use a map from source hex strings to Unicode sequences in place of page instructions.

Each instruction is an operator followed by an array of operands. Names retain their leading slash. Strings use lowercase hexadecimal byte values because a font may map the same byte to different characters. The input field uses Latin-1 as a one-to-one mapping from JSON code points to bytes. No font decoding occurs here.

```json
{
  "id": "operator-in-string",
  "clause": "7.3.4.2",
  "stream": "(ET) Tj",
  "expect": [["Tj", [{"bytes": "4554"}]]]
}
```

Use the [reference runner](../tests/differential/reference.py) to compare the hand-written answer with pypdf. For a disagreement, check the clause and raw input. Record [both results and the rule that resolves the difference](#reference-checks).

For file-level examples, use one page unless the case requires multiple pages. Put the synthetic PDF in [fixtures/synthetic](../fixtures/synthetic/) and name it in the case's `pdfs` list. Record the expected dictionary, encoded bytes and file digest in `REQUIRED_PDFS`. The checks cover object 7 in the two linearized greetings, object 5 in the other greetings and mapped-font fixture, and shared object 6 in the [three-page XObject example](xobjects.md#examples). Extend the file-to-case mapping and layout checks when adding another document. The suite also checks the decoded stream. The [Blood tests](../tests/specification/stream_tests.blood) also pin the known 44-byte payload and its independently compressed form.
