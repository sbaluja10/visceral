# Reading order from PDF text boxes

[PDF.js 6.5.438](https://github.com/mozilla/pdf.js/blob/v6.5.438/src/core/evaluator.js)
tracks a text run against its previous position in `compareWithLastPosition`.
`flushTextContentItem` appends that run after bidirectional processing.
This works for local spacing. When a writer paints a footer and then
returns to an earlier paragraph, the emitted items can still put the
footer first. Visceral compares the horizontal spans of the returning
line and earlier lines before regrouping the page. The overlap rule
and thresholds are local heuristics. No PDF.js code was incorporated.

For born-digital text, keep the original run index and compare `(x, y, width, height)` in a common coordinate system. The proposed geometric rules assume horizontal, left-to-right text and boxes fine enough to expose gaps. A single box spanning two columns hides the gutter.

1. **Use logical order when available.** [ISO 32000-1 §§14.7.3–4](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf#page=566) and [§§14.8.2.2–3](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf#page=583) distinguish logical structure from page content order. Walk `/StructTreeRoot` children in `/K` order, resolve each `/MCID` within its page or referenced stream, and omit explicit `/Artifact` sequences from logical text. Never sort by MCID. If references are cyclic, ambiguous or incomplete, fall back to geometry for the affected page to avoid losing or repeating text. Boxes alone cannot recover tags.

2. **Estimate spacing before joining lines.** [PdfPig’s Docstrum](https://github.com/UglyToad/PdfPig/blob/fd5afe846620c24ab25d25282e066b8cf80ce2f5/src/UglyToad.PdfPig.DocumentLayoutAnalysis/PageSegmenter/DocstrumBoundingBoxes.cs#L107-L230) separates nearest neighbours by angle and estimates within-line and between-line distances from histogram peaks. Use local peaks to join vertically overlapping neighbours across ordinary word gaps, then group compatible lines by spacing and horizontal overlap. Keep larger gaps open for layout analysis.

3. **Check for tables before committing to columns.** [Camelot Network](https://github.com/camelot-dev/camelot/blob/5e5fe3dcc3c9603ec93cb0d6378db06b5d429c31/docs/user/how-it-works.rst#L117-L128) prunes boxes lacking alignment on both axes. Look for repeated row positions and repeated left, centre or right cell anchors across rows. With consistent cell boundaries, treat the grid as one block and emit rows top to bottom, cells left to right, preserving empty slots. Two aligned prose columns can mimic a grid. Shared baselines alone are weak evidence.

4. **Find gutters within bands.** [PdfPig’s recursive XY cut](https://github.com/UglyToad/PdfPig/blob/fd5afe846620c24ab25d25282e066b8cf80ce2f5/src/UglyToad.PdfPig.DocumentLayoutAnalysis/PageSegmenter/RecursiveXYCut.cs#L103-L307) merges projected intervals and cuts at large gaps. [pdftotext++](https://github.com/ad-freiburg/pdftotext-plus-plus/blob/cca94e9f3e80c5df91847394d353f9af7808fb3a/src/ReadingOrderDetection.cpp#L349-L405) checks whether horizontal cuts expose vertical splits. Intersect wide x gaps over consecutive lines with text on both sides. Prefer a sustained gutter over individual line breaks. A crossing heading ends the band. Emit it once and recompute gutters below it. Recurse only when both children are nonempty.

5. **Derive precedence from the splits.** [pdftotext++ orders whole children](https://github.com/ad-freiburg/pdftotext-plus-plus/blob/cca94e9f3e80c5df91847394d353f9af7808fb3a/src/ReadingOrderDetection.cpp#L94-L135). Visit upper bands first and finish the left column before starting the right. For unresolved siblings, adapt [PdfPig’s interval graph](https://github.com/UglyToad/PdfPig/blob/fd5afe846620c24ab25d25282e066b8cf80ce2f5/src/UglyToad.PdfPig.DocumentLayoutAnalysis/ReadingOrderDetector/UnsupervisedReadingOrderDetector.cs#L117-L173). Add above-before-below edges for x-overlapping blocks separated vertically. Choose among zero-indegree blocks by top, left, then original index. Keep these comparisons local so aligned rows cannot interleave separate columns.

## What Visceral uses

[Document ordering](../src/document_order.blood) adapts the alignment
test in step 3 and the local section boundaries in steps 4 and 5.
It uses the PDF baseline and the measured left or right edge of each show.
It preserves the page’s upward y axis and uses the first label or heading
as the destination for each group. The changes do not implement a full
structure-tree walk, nearest-neighbour clustering or recursive XY cut.
See the [bounds and fallback rules](page-text.md#document-reading-order).

## Article margins

A journal can draw the entire right column first, then a short running
footer and finally a narrower editorial column on the left. A single
line can comprise many text shows, and a byline can use replacement
text for spacing. Sorting all shows by height risks interleaving the two
columns or splitting a name from its affiliation marker.

The [margin check](../src/document_order.blood) looks for a persistent
gap beside a descending block and moves whole record ranges. It uses
the title gap as the insertion point when present. It leaves ambiguous
titles, crossing replacement scopes and competing columns alone.
See the [example and verification limits](specification.md) and
[geometry requirements](page-text.md#document-reading-order).

An ordered passage sample measures the placement of marginal text
relative to the article. Publisher XML is useful for checking the
sequence within prose, but it can omit the surrounding page furniture.
Neither source determines a unique reading order for every marginal note.

## Split shows and running matter

[pdfblood 0.8.0](https://github.com/ohernandezdev/pdfblood/tree/v0.8.0/src)
uses local gap evidence in `words.blood`. Its `layout.blood` groups rows,
finds recurring edges and gaps and evaluates the text on each side of
a possible column cut. A useful distinction is that short gaps within
a run and long gutters between columns require different evidence.

Visceral's [block pass](../src/document_blocks.blood) uses the order in
which text shows descend as its starting point. It checks the horizontal
reach of those runs across vertical bands. This keeps a split label
together while allowing an independently placed field to move. For
scripts, [line placement](../src/document_lines.blood) compares measured
endpoints in common units before testing for a return to prose. The
implementation and thresholds are local. No pdfblood code or fitted
coefficients were used. See the [scope and limits](page-text.md#document-reading-order).
