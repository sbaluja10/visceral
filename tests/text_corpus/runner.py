"""Compare individual pages and complete documents on a stable public panel."""

from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess

from ..corpus.runner import child_limits
from . import diagnostics, inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCES = ("mupdf", "pdfium")
MODES = ("raw", "lines", "compact")
COMPLETE = {"nonempty", "blank"}
TAGGED_OPTIONS = dict(wide=True, empty_blocks=True, empty_pair=True, identity_holes=True, legacy_info=True, font_path=True, large_dict=True,
                      legacy_wrapper=True, supplementary_carry=True,
                      counted_flate=True, flate_lf_before_eol=True, missing_type=True, standard_type1=True, standard_symbolic=True, confirmed_winansi=True,
                      tounicode_gaps=True, pstricks_bullet=True, ts1=True, ec_typewriter=True, short_mapsto=True, adobe_cid=True, glyph_sequences=True, linearized=True, row_start=True, path_recovery=True, hybrid=True)
FATAL = {"timeout", "crash", "protocol_error"}


def adapter_source(source, *, tagged, wide=False, empty_blocks=False, empty_pair=False, identity_holes=False,
                   legacy_info=False, font_path=False, large_dict=False, legacy_wrapper=False, supplementary_carry=False, counted_flate=False, flate_lf_before_eol=False, missing_type=False, standard_type1=False, standard_symbolic=False, confirmed_winansi=False,
                   tounicode_gaps=False, pstricks_bullet=False, ts1=False, ec_typewriter=False, short_mapsto=False, adobe_cid=False, glyph_sequences=False, linearized=False, row_start=False, path_recovery=False, hybrid=False, input_limit=inputs.MAX_PDF):
    """Match only error variants available in the revision being measured."""
    code = (HERE / "adapter.blood.in").read_text()
    page = (source / "src/page_text.blood").read_text()
    instructions = (source / "src/instructions.blood").read_text()
    for name, available in (("paths", "PathScope" in instructions),
                            ("marked", "Marked(" in page), ("forms", "XObject(" in page)):
        before, rest = code.split(f"// @if {name}\n")
        section, after = rest.split("// @end\n", 1)
        code = before + (section if available else "") + after
    extra = ", allow_linearized: true" if linearized else ""
    if linearized and row_start:
        extra += ", allow_linearized_row_start: true"
    if hybrid:
        extra += ", allow_hybrid: true"
    limits = ".{ document: .{ allow_compact_object_zero: true" + extra + " } }" if tagged else ".{}"
    options = []
    if wide:
        options.append("allow_wide_simple_codespace: true")
    if empty_blocks:
        options.append("allow_empty_cmap_blocks: true")
    if empty_pair:
        options.append("allow_empty_cmap_pair: true")
    if identity_holes:
        options.append("allow_bmp_identity_holes: true")
    if legacy_info:
        options.append("allow_legacy_cid_info: true")
    if font_path:
        options.append("allow_font_path_cmap_name: true")
    if large_dict:
        options.append("allow_large_cmap_dict: true")
    if supplementary_carry:
        options.append("allow_supplementary_carry: true")
    if legacy_wrapper:
        options.append("allow_legacy_cmap_wrapper: true")
    settings = ["fonts: .{ " + ", ".join(options) + " }"] if options else []
    if counted_flate:
        extra = ", allow_flate_lf_before_eol: true" if tagged and flate_lf_before_eol else ""
        settings.append("decode: .{ flate_eol: .CountedEol" + extra + " }")
    if standard_type1:
        settings.append("allow_standard_type1: true")
    if standard_symbolic:
        settings.append("allow_standard_symbolic: true")
    if missing_type:
        settings.append("allow_missing_descriptor_type: true")
    if confirmed_winansi:
        settings.append("allow_confirmed_winansi: true")
    if tounicode_gaps:
        settings.append("allow_tounicode_gaps: true")
    if pstricks_bullet:
        settings.append("allow_pstricks_bullet: true")
    if ts1:
        settings.append("allow_ts1: true")
    if short_mapsto:
        settings.append("allow_short_mapsto: true")
    if ec_typewriter:
        settings.append("allow_ec_typewriter: true")
    if adobe_cid:
        settings.append("allow_adobe_cid: true")
    if glyph_sequences:
        settings.append("allow_glyph_sequences: true")
    if path_recovery:
        settings.append("allow_path_recovery: true")
    page_limits = ".{ " + ", ".join(settings) + " }" if settings else ".{}"
    code = code.replace("@PAGE_LIMITS@", page_limits)
    code = code.replace("@INPUT_LIMIT@", str(input_limit))
    return code.replace("@LIMITS@", limits).replace("@EXTRACT@", "extract_tagged" if tagged else "extract")


def build(source, directory, *, tagged, wide=False, empty_blocks=False, empty_pair=False, identity_holes=False,
          legacy_info=False, font_path=False, large_dict=False, legacy_wrapper=False, supplementary_carry=False, counted_flate=False, flate_lf_before_eol=False, missing_type=False, standard_type1=False, standard_symbolic=False, confirmed_winansi=False,
          tounicode_gaps=False, pstricks_bullet=False, ts1=False, ec_typewriter=False, short_mapsto=False, adobe_cid=False, glyph_sequences=False, linearized=False, row_start=False, path_recovery=False, hybrid=False, input_limit=inputs.MAX_PDF):
    shutil.copytree(source / "src", directory / "src")
    for name in ("package.blood", "package.lock"):
        shutil.copy(source / name, directory)
    code = adapter_source(source, tagged=tagged, wide=wide, empty_blocks=empty_blocks, empty_pair=empty_pair, identity_holes=identity_holes,
                          legacy_info=legacy_info, font_path=font_path, large_dict=large_dict,
                          legacy_wrapper=legacy_wrapper, supplementary_carry=supplementary_carry, counted_flate=counted_flate, flate_lf_before_eol=flate_lf_before_eol, missing_type=missing_type,
                          standard_type1=standard_type1, standard_symbolic=standard_symbolic, confirmed_winansi=confirmed_winansi,
                          tounicode_gaps=tounicode_gaps, pstricks_bullet=pstricks_bullet, ts1=ts1, ec_typewriter=ec_typewriter, short_mapsto=short_mapsto, adobe_cid=adobe_cid, glyph_sequences=glyph_sequences, linearized=linearized, row_start=row_start, path_recovery=path_recovery, hybrid=hybrid, input_limit=input_limit)
    (directory / "adapter.blood").write_text(code)
    subprocess.run(["blood", "--frozen", "build", "visceral.text_corpus.main",
                    "--release", "-o", "worker"], cwd=directory, check=True,
                   env={**os.environ, "BLOOD_THREADS": "1"})
    return directory / "worker"


def without_lines(text):
    return text.replace("\r", "").replace("\n", "")


def without_whitespace(text):
    return "".join(text.split())


def text_result(pages):
    def digest(strings):
        return sha256(json.dumps(strings, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

    compact = [without_whitespace(p) for p in pages]
    lines = [without_lines(p) for p in pages]
    return dict(status="nonempty" if any(compact) else "blank",
                raw=digest(pages), lines=digest(lines), compact=digest(compact))


def describe(pages):
    """Keep successful pages after an error, but never hash an incomplete document."""
    if not pages:
        raise ValueError("expected at least one page")
    results = [text_result([p]) if isinstance(p, str) else p for p in pages]
    failures = [p for p in results if p["status"] not in COMPLETE]
    document = failures[0] if failures else text_result(pages)
    return dict(document, pages=len(pages), done=len(pages) - len(failures), page_results=results)


def decode_page(row):
    if isinstance(row, str) and diagnostics.STAGE.get(row) in {"decode", "extract", "mapping"}:
        return {"status": diagnostics.STAGE[row], "reason": row}
    if not isinstance(row, list) or any(type(c) is not int for c in row):
        raise ValueError("invalid worker page")
    return "".join(map(chr, row))


def worker(command, data, timeout=5, *, limits=child_limits, page_text=None):
    """Optionally retain validated pages in the caller's list for in-memory scoring."""
    try:
        proc = subprocess.run([command], input=data, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=timeout, preexec_fn=limits)
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    if proc.returncode:
        return {"status": "crash", "exit": proc.returncode}
    try:
        if proc.stdout.startswith(b"["):
            rows = json.loads(proc.stdout)
            pages = [decode_page(row) for row in rows]
            result = describe(pages)
            if page_text is not None:
                page_text.extend(pages)
            return result
        if proc.stdout == b"empty 0 0":
            return dict(status="empty", pages=0, done=0)
        reason = proc.stdout.decode("ascii")
        if reason in diagnostics.REASONS["open"]:
            return dict(status="open", reason=reason, pages=0, done=0)
    except (ValueError, OverflowError, RecursionError):
        pass
    return {"status": "protocol_error"}


def reference_pages(data, *, record_unicode_errors=False):
    import pymupdf
    import pypdfium2

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        mupdf = [p.get_text("text", sort=False) for p in doc]
    strings = []
    with pypdfium2.PdfDocument(data) as doc:
        for page in doc:
            try:
                text = page.get_textpage()
                try:
                    strings.append(text.get_text_bounded(errors="strict"))
                except UnicodeDecodeError:
                    if not record_unicode_errors:
                        raise
                    strings.append({"status": "unicode_error"})
                finally:
                    text.close()
            finally:
                page.close()
    return {"mupdf": mupdf, "pdfium": strings}


def references(data, *, record_unicode_errors=False):
    pages = reference_pages(data, record_unicode_errors=record_unicode_errors)
    return {name: describe(text) for name, text in pages.items()}


def agreements(result, refs):
    if result["status"] != "nonempty":
        return set()
    return {f"{name}_{key}" for name, ref in refs.items() for key in MODES
            if ref["status"] == "nonempty" and result[key] == ref[key]}


def compare(old, new, refs):
    """A gain on a different file or reference cannot offset a regression."""
    if old["status"] in FATAL or new["status"] in FATAL:
        return "worker_failure"
    # Only an open failure has no page count. A successful empty read reports zero.
    if new["status"] != "open" and any(new["pages"] != r["pages"] for r in refs.values()):
        return "wrong_page_count"
    if new["status"] not in COMPLETE:
        if old["status"] in COMPLETE:
            return "lost_document"
        if (old["pages"] and not new["pages"]) or new["done"] < old["done"]:
            return "lost_pages"
        return "advanced" if new["done"] > old["done"] or new["pages"] > old["pages"] else "blocked"
    return compare_text(old, new, refs, "document")


def compare_text(old, new, refs, unit):
    if new["status"] not in COMPLETE:
        return "lost_page" if old["status"] in COMPLETE else "blocked"
    if all(new["status"] != r["status"] for r in refs.values()):
        return "wrong_blank_status"
    if old["status"] not in COMPLETE:
        return "new_" + unit
    left, right = agreements(old, refs), agreements(new, refs)
    if left - right:
        return "lost_agreement"
    if old["raw"] == new["raw"]:
        return "unchanged"
    if right - left:
        return "better_agreement"
    return "changed_text"


FAILURES = {"worker_failure", "wrong_page_count", "wrong_blank_status", "lost_document",
            "lost_pages", "lost_page", "lost_agreement", "changed_text"}


def compare_file(case, old, new, refs):
    n = refs["mupdf"]["pages"]
    if refs["pdfium"]["pages"] != n:
        raise ValueError("reference page counts disagree")

    def checked(doc):
        # A truncated output cannot be credited as a shorter complete PDF.
        if doc["status"] not in FATAL and doc["status"] != "open" and doc["pages"] != n:
            return dict(status="wrong_page_count", pages=doc["pages"], done=0)
        return doc

    def page(doc, i):
        if "page_results" not in doc:
            return {key: doc[key] for key in ("status", "reason") if key in doc}
        return doc["page_results"][i]

    old, new = checked(old), checked(new)
    pages = []
    for i in range(n):
        before, after = page(old, i), page(new, i)
        targets = {e: page(refs[e], i) for e in REFERENCES}
        pages.append(dict(page=i + 1, base=before, head=after, **targets,
                          change=compare_text(before, after, targets, "page")))
    # Store each digest only once, beside the matching physical page.
    documents = {k: {key: v for key, v in doc.items() if key != "page_results"}
                 for k, doc in dict(base=old, head=new, **refs).items()}
    return dict(case, **documents, change=compare(old, new, refs), pages=pages)


def evaluate(directory, before, after):
    if version("pymupdf") != "1.26.7" or version("pypdfium2") != "5.16.1":
        raise RuntimeError("install the pinned benchmarks/documents/requirements.txt")
    rows = []
    for case in inputs.panel():
        data = inputs.read(directory, case)
        refs = references(data)
        old, new = worker(before, data), worker(after, data)
        rows.append(compare_file(case, old, new, refs))
    if sum(len(r["pages"]) for r in rows) != 973:
        raise ValueError("unexpected public panel page count")
    return rows


def counts(rows, side):
    result = Counter(total=len(rows), nonempty=0, blank=0, failed=0, unopened=0)
    for r in rows:
        item = r[side]
        result[item["status"] if item["status"] in COMPLETE else "failed"] += 1
        if item["status"] == "open":
            result["unopened"] += 1
        if "done" in item:
            result["completed_pages"] += item["done"]
        matches = agreements(item, {e: r[e] for e in REFERENCES})
        result.update(matches)
        for mode in MODES:
            if all(f"{e}_{mode}" in matches for e in REFERENCES):
                result["both_" + mode] += 1
    return result
