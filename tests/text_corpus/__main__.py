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
from .runner import FAILURES, ROOT, build, counts, evaluate


def base_has_repair(source):
    return "allow_wide_simple_codespace: bool" in (source / "src/page_fonts.blood").read_text()


def base_has_counted_flate(source):
    return "flate_eol: visceral.filters.FlateEol" in (source / "src/reader.blood").read_text()


def profile(tagged, *, wide=True, counted_flate=True):
    if not tagged:
        return "standard"
    return ("tagged + compact" + (" + wide simple-font repair" if wide else "")
            + (" + counted Flate LF/CRLF/CR" if counted_flate else ""))


def make_report(rows, checks, base, head, old_tagged, tagged, *, old_wide=False, old_counted_flate=False):
    pages = [p for row in rows for p in row["pages"]]
    failed = (any(r["change"] in FAILURES for r in rows + pages)
              or any(c["failed"] for c in checks))
    reasons = {side: diagnostics.empty() for side in ("base", "head")}
    for row in rows:
        for side in reasons:
            diagnostics.record(reasons[side], row[side], (page[side] for page in row["pages"]))
    return dict(base=base, head=head,
                base_profile=profile(old_tagged, wide=old_wide, counted_flate=old_counted_flate),
                head_profile=profile(tagged),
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
        # A queue dispatch runs on main but checks out the proposed merge.
        head = (subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
                if os.environ.get("GITHUB_ACTIONS") else "working tree")
        # Allow an initial landing on pre-tagged main, but never silently
        # fall back to the legacy API once tagged extraction is available.
        old_tagged = (source / "src/tagged_page_text.blood").is_file()
        tagged = old_tagged or (ROOT / "src/tagged_page_text.blood").is_file()
        # An older base can lack either option. Require both on the candidate so
        # removing the option cannot silently downgrade the measured reader.
        old_wide = old_tagged and base_has_repair(source)
        old_counted_flate = old_tagged and base_has_counted_flate(source)
        with ThreadPoolExecutor(max_workers=2) as pool:
            old = pool.submit(build, source, tmp / "old", tagged=old_tagged, wide=old_wide,
                              counted_flate=old_counted_flate)
            new = pool.submit(build, ROOT, tmp / "new", tagged=tagged, wide=tagged, counted_flate=tagged)
            inputs.prepare(args.inputs)
        before, after = old.result(), new.result()
        checks = controls(before, after, tagged=tagged)
        rows = evaluate(args.inputs, before, after)
    report = make_report(rows, checks, base, head, old_tagged, tagged, old_wide=old_wide,
                         old_counted_flate=old_counted_flate)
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
