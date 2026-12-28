"""Fixed public reason codes. Do not put arbitrary parser output into reports."""
from collections import Counter

REASONS = {
    "open": {"malformed_index", "hybrid_index", "xref_stream", "encrypted", "index_limit",
             "object_load", "page_tree", "document"},
    "decode": {"flate", "ascii85", "unsupported_filter", "decode_limit", "filter_chain",
               "external_stream", "page_data"},
    "extract": {"unsupported_operator", "path_scope", "font_selection", "instruction", "cmap_range",
                "cmap_utf16", "cmap_malformed", "cmap", "simple_codespace", "font_resolution",
                "font_metadata", "symbolic_encoding", "differences", "font_encoding", "composite_font",
                "text_runs", "actual_text", "content_syntax", "marked_content", "xobject", "form", "text_output"},
    "mapping": {"missing_map", "unmapped", "outside_codespace"},
}
STAGE = {reason: stage for stage, reasons in REASONS.items() for reason in reasons}
WORKER_FAILURES = {"timeout", "crash", "protocol_error", "wrong_page_count"}


def empty():
    return dict(first=Counter(), pages=Counter(),
                partial=Counter(documents=0, nonempty_pages=0, after_error=0, one_failed_page=0))


def record(totals, doc, pages):
    """Count a PDF once by first failure and count each physical page separately."""
    if doc["status"] in ("nonempty", "blank"):
        return
    if doc["status"] in WORKER_FAILURES:
        totals["first"][doc["status"]] += 1
        totals["pages"][doc["status"]] += sum(1 for _ in pages)
        return
    totals["first"][doc["reason"]] += 1
    failed = text = later = 0
    for page in pages:
        if page["status"] == "nonempty":
            text += 1
            later += int(failed > 0)
        elif page["status"] != "blank":
            totals["pages"][page["reason"]] += 1
            failed += 1
    if text:
        totals["partial"].update(documents=1, nonempty_pages=text, after_error=later,
                                 one_failed_page=int(failed == 1))


def table(current, previous=None):
    partial = current["partial"]
    lines = ["### Why PDFs failed", "",
             f"**{partial['documents']:,} incomplete PDFs** still yielded {partial['nonempty_pages']:,} "
             f"pages with text, including {partial['after_error']:,} after an earlier error. "
             f"Of these PDFs, {partial['one_failed_page']:,} failed on just one page.", "",
             "Each PDF counts once at its first error. Each failed page counts under its own cause. "
             "If a file cannot open, its pages inherit the opening error.", "",
             "| Stage | Reason | PDFs | Change | Pages | Change |", "|---|---|---:|---:|---:|---:|"]
    reasons = set(current["first"]) | set(current["pages"])
    if previous:
        reasons.update(previous["first"])
        reasons.update(previous["pages"])
    for reason in sorted(reasons, key=lambda k: (-current["first"].get(k, 0), k)):
        cells = [STAGE.get(reason, "worker"), reason.replace("_", " ")]
        for unit in ("first", "pages"):
            value = current[unit].get(reason, 0)
            delta = f"{value - previous[unit].get(reason, 0):+,}" if previous else "—"
            cells.extend((f"{value:,}", delta))
        lines.append("| " + " | ".join(cells) + " |")
    return lines
