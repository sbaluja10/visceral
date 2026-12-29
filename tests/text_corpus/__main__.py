"""Run the differential text gate and leave only hashes, counts and labels in CI."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from . import diagnostics, inputs
from .controls import controls
from .runner import FAILURES, ROOT, TAGGED_OPTIONS, build, counts, evaluate


def base_options(source, tagged):
    fonts = (source / "src/page_fonts.blood").read_text() if tagged else ""
    reader = (source / "src/reader.blood").read_text() if tagged else ""
    page = (source / "src/page_text.blood").read_text() if tagged else ""
    document = (source / "src/document.blood").read_text() if tagged else ""
    counted = "flate_eol: visceral.filters.FlateEol" in reader
    linearized = "allow_linearized: bool" in document
    return dict(linearized=linearized, hybrid="allow_hybrid: bool" in document,
                row_start=linearized and "allow_linearized_row_start: bool" in document,
                standard_type1="allow_standard_type1: bool" in page,
                standard_symbolic="allow_standard_symbolic: bool" in page,
                glyph_sequences="allow_glyph_sequences: bool" in page,
                tounicode_gaps="allow_tounicode_gaps: bool" in page,
                pstricks_bullet="allow_pstricks_bullet: bool" in page,
                ts1="allow_ts1: bool" in page,
                short_mapsto="allow_short_mapsto: bool" in page,
                ec_typewriter="allow_ec_typewriter: bool" in page,
                adobe_cid="allow_adobe_cid: bool" in page,
                path_recovery="allow_path_recovery: bool" in page,
                confirmed_winansi="allow_confirmed_winansi: bool" in page,
                missing_type="allow_missing_descriptor_type: bool" in page,
                counted_flate=counted,
                flate_lf_before_eol=counted and "allow_flate_lf_before_eol: bool" in reader,
                legacy_info="allow_legacy_cid_info: bool" in fonts,
                font_path="allow_font_path_cmap_name: bool" in fonts,
                large_dict="allow_large_cmap_dict: bool" in fonts,
                supplementary_carry="allow_supplementary_carry: bool" in fonts,
                legacy_wrapper="allow_legacy_cmap_wrapper: bool" in fonts,
                identity_holes="allow_bmp_identity_holes: bool" in fonts,
                wide="allow_wide_simple_codespace: bool" in fonts,
                empty_pair="allow_empty_cmap_pair: bool" in fonts,
                empty_blocks="allow_empty_cmap_blocks: bool" in fonts)


def profile(tagged, *, wide=False, empty_blocks=False, empty_pair=False, identity_holes=False, legacy_info=False,
            font_path=False, large_dict=False, legacy_wrapper=False, supplementary_carry=False,
            counted_flate=False, flate_lf_before_eol=False, missing_type=False, standard_type1=False, standard_symbolic=False, confirmed_winansi=False,
            tounicode_gaps=False, pstricks_bullet=False, ts1=False, ec_typewriter=False, short_mapsto=False, adobe_cid=False, glyph_sequences=False, linearized=False, row_start=False, path_recovery=False, hybrid=False):
    if not tagged:
        return "standard"
    return ("tagged + compact" + (" + wide simple-font repair" if wide else "")
            + (" + empty ToUnicode blocks" if empty_blocks else "")
            + (" + empty one-byte CMap pair" if empty_pair else "")
            + (" + BMP identity holes" if identity_holes else "")
            + (" + legacy CIDSystemInfo" if legacy_info else "")
            + (" + font path CMapName" if font_path else "")
            + (" + large CMap wrapper" if large_dict else "")
            + (" + supplementary range carry" if supplementary_carry else "")
            + (" + legacy CMap wrapper" if legacy_wrapper else "")
            + (" + counted Flate LF/CRLF/CR" if counted_flate else "")
            + (" + Flate LF before LF/CRLF" if counted_flate and flate_lf_before_eol else "")
            + (" + omitted descriptor Type" if missing_type else "")
            + (" + standard Latin Type 1" if standard_type1 else "")
            + (" + standard Symbol and ZapfDingbats" if standard_symbolic else "")
            + (" + Type1C-confirmed WinAnsi" if confirmed_winansi else "")
            + (" + explicit encoding for ToUnicode gaps" if tounicode_gaps else "")
            + (" + PSTricks bullet" if pstricks_bullet else "")
            + (" + pdfTeX TS1" if ts1 else "")
            + (" + short mapsto" if short_mapsto else "")
            + (" + EC Typewriter" if ec_typewriter else "")
            + (" + Adobe CID maps" if adobe_cid else "")
            + (" + Adobe glyph sequences" if glyph_sequences else "")
            + (" + path recovery" if path_recovery else "")
            + (" + linearized tables and streams" if linearized else "")
            + (" + classic /T at row start" if linearized and row_start else "")
            + (" + hybrid indexes" if hybrid else ""))


def make_report(rows, checks, base, head, old_tagged, tagged, *, old_options=None):
    pages = [p for row in rows for p in row["pages"]]
    failed = (any(r["change"] in FAILURES for r in rows + pages)
              or any(c["failed"] for c in checks))
    reasons = {side: diagnostics.empty() for side in ("base", "head")}
    for row in rows:
        for side in reasons:
            diagnostics.record(reasons[side], row[side], (page[side] for page in row["pages"]))
    return dict(base=base, head=head, base_profile=profile(old_tagged, **(old_options or {})),
                head_profile=profile(tagged, **TAGGED_OPTIONS),
                totals={s: counts(rows, s) for s in ("base", "head")},
                page_totals={s: counts(pages, s) for s in ("base", "head")},
                failures=reasons, controls=checks, files=rows, failed=failed)


def coverage_table(totals, *, pages=False):
    title = "Physical pages" if pages else "Documents"
    lines = [f"| {title} | Base | Candidate | Change |", "|---|---:|---:|---:|"]
    keys = (("nonempty", "Nonempty"), ("blank", "Blank"), ("failed", "Failed"))
    if pages:
        keys += (("unopened", "Failed because the PDF did not open"),)
    else:
        keys += (("completed_pages", "Pages extracted"),)
    keys += (("mupdf_raw", "Exact match to PyMuPDF"), ("pdfium_raw", "Exact match to PDFium"),
             ("both_raw", "Exact match to both"), ("both_lines", "Both, ignoring CR/LF"),
             ("both_compact", "Both, ignoring whitespace"),
             ("mupdf_compact", "PyMuPDF, ignoring whitespace"),
             ("pdfium_compact", "PDFium, ignoring whitespace"))
    n = totals["head"]["total"]
    for key, label in keys:
        old, new = (totals[side].get(key, 0) for side in ("base", "head"))
        if pages and key in ("nonempty", "blank", "failed"):
            lines.append(f"| {label} | {old} ({old / n:.1%}) | {new} ({new / n:.1%}) | {new - old:+} |")
        else:
            lines.append(f"| {label} | {old} | {new} | {new - old:+} |")
    return lines


def summary(report):
    rows = report["files"]
    lines = ["## Full-document text extraction", "",
             f"Base `{report['base']}` → candidate `{report['head']}`",
             "", f"Reader profile · {report['base_profile']} → {report['head_profile']}",
             "", *coverage_table(report["totals"])]
    changes = Counter(r["change"] for r in rows)
    failures = [r for r in rows if r["change"] in FAILURES]
    lines.extend(["", f"**{len(failures)} flagged documents** · {changes['new_document']} newly completed "
                  f"· {changes['better_agreement']} closer matches · {changes['advanced']} partial advances",
                  "", "Fixed 64 TeX Live + 64 DocLayNet PDFs. Text matches exclude blanks."])
    for row in failures[:20]:
        lines.append(f"- `{row['sha256'][:12]}` {row['change']} "
                     f"({row['base']['status']} → {row['head']['status']})")
    n = report["page_totals"]["head"]["total"]
    lines.extend(["", f"### Page coverage ({n} pages)", "",
                  *coverage_table(report["page_totals"], pages=True)])
    flagged = [(r, p) for r in rows for p in r["pages"] if p["change"] in FAILURES]
    lines.extend(["", f"**{len(flagged)} flagged pages** · Includes pages after an earlier failure."])
    for row, page in flagged[:20]:
        lines.append(f"- `{row['sha256'][:12]}` page {page['page']} · {page['change']} "
                     f"({page['base']['status']} → {page['head']['status']})")
    lines.extend(["", *diagnostics.table(report["failures"]["head"], report["failures"]["base"]),
                  "", "**Separate controls**", ""])
    for case in report["controls"]:
        if case["failed"] or case.get("base") != case["head"] or case["name"] in ("dash", "colour", "form"):
            lines.append(f"- {case['name']} · {case.get('base', 'expected rejection')} → {case['head']}"
                         + (" **FAIL**" if case["failed"] else ""))
    lines.append("\nSee the text-corpus artifact for every file, page and reference digest.")
    return "\n".join(lines) + "\n"


def export_base(revision, dest):
    sha = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                   revision + "^{commit}"], text=True).strip()
    data = subprocess.check_output(["git", "archive", sha, "src", "package.blood", "package.lock"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(dest, filter="data")
    return sha


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", default="origin/main")
    cli.add_argument("--base-dir", type=Path, default=os.environ.get("TEXT_CORPUS_BASE_DIR"),
                     help="already exported parser source for offline replay")
    cli.add_argument("--inputs", type=Path, default=ROOT / ".benchmarks/text-panel")
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = args.base_dir or tmp / "source"
        base = args.base if args.base_dir else export_base(args.base, source)
        # Record the exact checkout tested by the workflow.
        head = (subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
                if os.environ.get("GITHUB_ACTIONS") else "working tree")
        # Allow an initial landing on pre-tagged main, but never silently
        # fall back to the legacy API once tagged extraction is available.
        old_tagged = (source / "src/tagged_page_text.blood").is_file()
        tagged = old_tagged or (ROOT / "src/tagged_page_text.blood").is_file()
        # Use only supported options on the base. Require the full tagged
        # profile on the candidate so a removed setting fails the build.
        old_options = base_options(source, old_tagged)
        with ThreadPoolExecutor(max_workers=2) as pool:
            old = pool.submit(build, source, tmp / "old", tagged=old_tagged, **old_options)
            new = pool.submit(build, ROOT, tmp / "new", tagged=tagged, **(TAGGED_OPTIONS if tagged else {}))
            inputs.prepare(args.inputs)
        before, after = old.result(), new.result()
        checks = controls(before, after, tagged=tagged)
        rows = evaluate(args.inputs, before, after)
    report = make_report(rows, checks, base, head, old_tagged, tagged, old_options=old_options)
    output = ROOT / ".reports/text-corpus.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    text = summary(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(text)
    return int(report["failed"])


if __name__ == "__main__":
    raise SystemExit(main())
