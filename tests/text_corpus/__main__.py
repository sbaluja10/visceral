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

from . import inputs
from .controls import controls
from .runner import FAILURES, ROOT, build, counts, evaluate


def summary(report):
    rows = report["files"]
    totals = report["totals"]
    lines = ["## Full-document text extraction", "",
             f"Base `{report['base']}` → candidate `{report['head']}`",
             "", f"Reader profile · {report['base_profile']} → {report['head_profile']}",
             "", "| Public panel | Base | Candidate | Change |", "|---|---:|---:|---:|"]
    for key, label in (("nonempty", "Nonempty documents"), ("blank", "Blank documents"),
                       ("failed", "Incomplete documents"), ("completed_pages", "Pages extracted"),
                       ("mupdf_raw", "Exact match to PyMuPDF"), ("pdfium_raw", "Exact match to PDFium"),
                       ("both_raw", "Exact match to both"), ("both_lines", "Both, ignoring CR/LF"),
                       ("both_compact", "Both, ignoring whitespace"),
                       ("mupdf_compact", "PyMuPDF, ignoring whitespace"),
                       ("pdfium_compact", "PDFium, ignoring whitespace")):
        old, new = (totals[side].get(key, 0) for side in ("base", "head"))
        lines.append(f"| {label} | {old} | {new} | {new - old:+} |")
    changes = Counter(r["change"] for r in rows)
    failures = [r for r in rows if r["change"] in FAILURES]
    lines.extend(["", f"**{len(failures)} flagged documents** · {changes['new_document']} newly completed "
                  f"· {changes['better_agreement']} closer matches · {changes['advanced']} partial advances",
                  "", "Fixed 64 TeX Live + 64 DocLayNet PDFs. Text matches exclude blanks. "
                  "Page totals include completed pages before a rejection."])
    for row in failures[:20]:
        lines.append(f"- `{row['sha256'][:12]}` {row['change']} "
                     f"({row['base']['status']} → {row['head']['status']})")
    lines.extend(["", "**Separate controls**", ""])
    for case in report["controls"]:
        if case["failed"] or case.get("base") != case["head"] or case["name"] in ("dash", "colour", "form"):
            lines.append(f"- {case['name']} · {case.get('base', 'expected rejection')} → {case['head']}"
                         + (" **FAIL**" if case["failed"] else ""))
    lines.append("\nSee the text-corpus artifact for per-document results and both reference digests.")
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
        head = os.environ.get("GITHUB_SHA", "working tree")
        # Allow an initial landing on pre-tagged main, but never silently
        # fall back to the legacy API once tagged extraction is available.
        old_tagged = (source / "src/tagged_page_text.blood").is_file()
        tagged = old_tagged or (ROOT / "src/tagged_page_text.blood").is_file()
        with ThreadPoolExecutor(max_workers=2) as pool:
            old = pool.submit(build, source, tmp / "old", tagged=old_tagged)
            new = pool.submit(build, ROOT, tmp / "new", tagged=tagged)
            inputs.prepare(args.inputs)
        before, after = old.result(), new.result()
        checks = controls(before, after, tagged=tagged)
        rows = evaluate(args.inputs, before, after)
    totals = {side: counts(rows, side) for side in ("base", "head")}
    failed = any(r["change"] in FAILURES for r in rows) or any(c["failed"] for c in checks)
    report = dict(base=base, head=head, base_profile="tagged + compact" if old_tagged else "standard",
                  head_profile="tagged + compact" if tagged else "standard",
                  totals=totals, controls=checks, files=rows, failed=failed)
    output = ROOT / ".reports/text-corpus.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    text = summary(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(text)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
