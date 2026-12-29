"""Publish summary-only history on a dedicated branch, never on main."""
import json
import os
import re
import subprocess

from tests.text_corpus import diagnostics
from . import full_characters, full_truth
from .full_corpus import DOCUMENTS, INVOICES, PAGES, VERSIONS
from .full_inputs import MEMBERSHIP

BRANCH = "refs/heads/pdf-coverage"
PROFILE_OPTIONS = {
    "allow_standard_type1": "StandardEncoding for the twelve bare Latin Type 1 fonts",
    "allow_standard_symbolic": "built-in encodings for bare Symbol and ZapfDingbats",
    "allow_tounicode_gaps": "explicit encoding for ToUnicode gaps",
    "allow_glyph_sequences": "Adobe glyph sequences",
    "allow_adobe_cid": "Adobe CID maps for GB1 and Japan1",
    "allow_path_recovery": "path recovery for empty fills, device colours, line width and leading clips",
    "allow_confirmed_winansi": "Type1C-confirmed WinAnsi",
    "allow_ec_typewriter": "EC Typewriter",
    "allow_short_mapsto": "short mapsto",
    "allow_ts1": "pdfTeX TS1",
    "allow_pstricks_bullet": "PSTricks bullet",
    "allow_hybrid": "hybrid indexes",
    "allow_linearized": "linearized tables and streams",
    "allow_linearized_row_start": "classic /T at row start",
    "allow_missing_descriptor_type": "support for omitted descriptor Type",
    "wide_simple_codespace": "wide simple-font codespace repair",
    "empty_cmap_blocks": "empty mapping blocks in populated ToUnicode maps",
    "empty_cmap_pair": "empty one-byte CMap pair",
    "bmp_identity_holes": "unmapped surrogate rows in BMP identity maps",
    "legacy_cid_info": "legacy CIDSystemInfo headers",
    "font_path_cmap_name": "font path CMapName headers",
    "large_cmap_dict": "CMap wrapper capacities through 256",
    "legacy_cmap_wrapper": "legacy CMap wrappers",
    "supplementary_carry": "supplementary range carry",
    "allow_flate_lf_before_eol": "Flate LF before LF/CRLF",
    "counted_flate_eol": "counted Flate line endings (LF, CRLF or CR)",
}
ROWS = (("nonempty", "Complete with text"), ("blank", "Complete but blank"), ("failed", "Failed"),
        ("both_raw", "Agrees with both verbatim"), ("both_lines", "Agrees with both without CR/LF"),
        ("both_compact", "Agrees with both without whitespace"))

def validate(report, *, historical=False):
    if not re.fullmatch("[0-9a-f]{40}", report["revision"]) or report["membership"] != MEMBERSHIP:
        raise ValueError("Wrong revision or dataset")
    if report["invoice_controls"] != INVOICES or report["references"] != VERSIONS:
        raise ValueError("Invalid controls or reference versions")
    if any(type(report.get(key, False)) is not bool for key in PROFILE_OPTIONS):
        raise ValueError("Invalid reader profile")
    for name, target in (("documents", DOCUMENTS), ("pages", PAGES)):
        counts = report[name]
        if any(type(v) is not int or v < 0 for v in counts.values()):
            raise ValueError("Invalid count")
        if counts["total"] != target or sum(counts[k] for k in ("nonempty", "blank", "failed")) != target:
            raise ValueError("Incomplete benchmark")
        if not (0 <= counts.get("both_raw", 0) <= counts.get("both_lines", 0)
                <= counts.get("both_compact", 0) <= counts["nonempty"]):
            raise ValueError("Inconsistent agreement totals")
    if not historical or "characters" in report or "rapidfuzz" in report:
        full_characters.validate(report)
    if not historical or "known_text" in report:
        full_truth.validate(report.get("known_text"))
        docs = report["documents"]
        if not docs.get("both_lines", 0) <= docs.get("readers_agree", -1) <= docs["nonempty"]:
            raise ValueError("Inconsistent reference agreement")
    if historical and "failures" not in report:
        return
    details = report.get("failures", {})
    if not isinstance(details, dict) or details.keys() != {"first", "pages", "partial"}:
        raise ValueError("Invalid failure fields")
    for key, unit in (("first", "documents"), ("pages", "pages")):
        by_reason = details.get(key)
        if (not isinstance(by_reason, dict) or not by_reason.keys() <= diagnostics.STAGE.keys()
                or any(type(v) is not int or v < 0 for v in by_reason.values())
                or sum(by_reason.values()) != report[unit]["failed"]):
            raise ValueError(f"Invalid failure counts for {unit}")
        by_stage = {stage: sum(by_reason.get(reason, 0) for reason in names)
                    for stage, names in diagnostics.REASONS.items()}
        if by_stage["open"] != report[unit]["unopened"]:
            raise ValueError("Inconsistent unopened totals")
        if key == "first" and {s: n for s, n in by_stage.items() if n} != report["first_errors"]:
            raise ValueError("Inconsistent failure stages")
    if any(n > details["pages"].get(reason, 0) for reason, n in details["first"].items()):
        raise ValueError("More first failures than failed pages for a reason")
    partial = details["partial"]
    if (not isinstance(partial, dict) or partial.keys() != diagnostics.empty()["partial"].keys()
            or any(type(v) is not int or v < 0 for v in partial.values())
            or not partial["one_failed_page"] <= partial["documents"] <= report["documents"]["failed"] - report["documents"]["unopened"]
            or not partial["after_error"] <= partial["nonempty_pages"] <= report["pages"]["nonempty"]
            or (partial["nonempty_pages"] and not partial["documents"])
            or partial["documents"] > partial["nonempty_pages"]):
        raise ValueError("Invalid partial progress")


def percent(numerator, denominator):
    return f"{numerator / denominator:.2%}" if denominator else "n/a"


def agreement(counts, mode):
    length = counts[mode + "_reference"]
    return percent(max(0, length - counts[mode + "_edits"]), length)


def character_table(report):
    lines = ["### Character agreement", "",
             "Each insertion, deletion or substitution costs one edit. We sum Levenshtein distances "
             "page by page and divide by the total reference characters to get the character error rate (CER). "
             "Agreement is 100% minus CER, with a minimum of 0%. The readers can disagree with each other.", "",
             "| Reference | Text compared | Edits | Reference characters | CER | Agreement |",
             "|---|---|---:|---:|---:|---:|"]
    for name, label in full_characters.READERS.items():
        counts = report["characters"][name]
        for mode, description in (("raw", "Verbatim"), ("lines", "Without CR/LF"), ("compact", "Without whitespace")):
            edits, length = counts[mode + "_edits"], counts[mode + "_reference"]
            lines.append(f"| {label} | {description} | {edits:,} | {length:,} | {percent(edits, length)} "
                         f"| {agreement(counts, mode)} |")
    pages = report["pages"]
    lines += ["", f"Visceral completed {pages['nonempty'] + pages['blank']:,} pages, including "
              f"{pages['blank']:,} blank pages. We exclude {pages['failed']:,} failed pages. "
              "If Visceral’s output is empty after applying the selected whitespace rules, "
              "each remaining reference character counts as a deletion.", ""]
    for name, label in full_characters.READERS.items():
        counts = report["characters"][name]
        lines.append(f"- {label} compared on {counts['pages']:,} pages "
                     f"({counts['unavailable']:,} excluded for Unicode errors).")
    return lines


def known_text_table(report):
    lines = ["### Checks against known text", "",
             "These separate samples compare Visceral with the text used to create the PDF or with "
             "the publisher’s HTML. Missing results count as deleting the entire expected text.", "",
             "| Sample | Exact matches | Missing | Edits | Expected characters | Character accuracy |",
             "|---|---:|---:|---:|---:|---:|"]
    for key, label in (("invoices", "Generated invoices"), ("layouts", "Tables, equations and multilingual text"),
                       ("abstracts", "RFC abstracts")):
        row = report["known_text"][key]
        n = row["reference"]
        lines.append(f"| {label} | {row['exact']:,} / {row['cases']:,} | {row['missing']} | "
                     f"{row['edits']:,} | {n:,} | {percent(max(0, n - row['edits']), n)} |")
    lines += ["", "Invoices ignore line breaks. The other generated files preserve the text in drawing order. "
              "The RFC comparison covers first-page abstracts only, ignoring whitespace and expanding Latin ligatures. "
              "These samples cannot establish accuracy on the public corpus."]
    return lines


def report_md(report, previous=None):
    validate(report)
    if previous:
        validate(previous, historical=True)
    url = "https://github.com/" + os.environ["GITHUB_REPOSITORY"]
    sha = report["revision"]
    lines = ["# PDF text coverage", "", f"[Tested commit `{sha[:12]}`]({url}/commit/{sha}) · "
             f"[Run and digests]({url}/actions/runs/{report['run']}) · "
             f"[History]({url}/commits/pdf-coverage)", ""]
    docs = report["documents"]
    matched, extracted = docs.get("both_lines", 0), docs["nonempty"]
    lines += [f"**{matched:,} of {extracted:,} PDFs with text ({percent(matched, extracted)})** matched "
              f"both reference readers after removing only line breaks. This is "
              f"{percent(matched, docs['total'])} of all {docs['total']:,} PDFs. "
              f"PyMuPDF and PDFium returned matching nonempty text on {docs['readers_agree']:,} of these PDFs "
              f"({percent(docs['readers_agree'], extracted)}), the maximum possible match rate against both. "
              "See [character agreement](#character-agreement) for the size of the differences.", ""]
    if previous:
        base = previous["revision"]
        lines += [f"Changes since [`{base[:12]}`]({url}/compare/{base}...{sha}).", ""]
    lines += ["| Outcome | PDFs | Change | Pages | Change |", "|---|---:|---:|---:|---:|"]
    for key, label in (("total", "Total"), *ROWS):
        cells = []
        for unit in ("documents", "pages"):
            value = report[unit].get(key, 0)
            change = f"{value - previous[unit].get(key, 0):+,}" if previous else "—"
            cells.extend((f"{value:,}", change))
        lines.append("| " + " | ".join([label, *cells]) + " |")
    options = ["compact cross-reference support"]
    options.extend(label for key, label in PROFILE_OPTIONS.items() if report.get(key))
    profile = "The tagged reader uses " + ", ".join(options)
    if previous and any(previous.get(key, False) != report.get(key, False) for key in PROFILE_OPTIONS):
        profile += ". The reader profile changed since the previous run"
    lines += ["", profile + ". A complete PDF needs every page "
              "to succeed with no missing character mappings. Pages count independently after errors. "
              "Only PDFs and pages with text can earn a whole-document or whole-page match.",
              "", *character_table(report),
              "", *known_text_table(report),
              "", *diagnostics.table(report["failures"], previous.get("failures") if previous else None),
              "", "No PDF files or text are published.", ""]
    return "\n".join(lines)


def badge(revision, *values):
    title = ", ".join(f"{label} {value}" for label, value in values) + f" at {revision[:7]}"
    width = 186 * len(values) - 4
    groups = []
    for index, (label, value) in enumerate(values):
        groups.append(f"""<g transform="translate({186 * index} 0)">
<rect width="182" height="20" rx="3" fill="#535960"/>
<path fill="#086b73" d="M121 0h58q3 0 3 3v14q0 3-3 3h-58z"/>
<g fill="white" font-family="Verdana,sans-serif" font-size="11" text-anchor="middle">
<text x="60" y="14">{label}</text><text x="151" y="14">{value}</text></g></g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" viewBox="0 0 {width} 20" role="img" aria-label="{title}">
<title>{title}</title>
{''.join(groups)}</svg>
"""


def git(*args, data=None):
    return subprocess.check_output(["git", *args], text=True, input=data).strip()


def publish(report):
    # Older revisions have no diagnostic fields. Only allow them through
    # the ancestry checks, so a redundant retry can finish without writing.
    validate(report, historical=True)
    sha = report["revision"]
    git("merge-base", "--is-ancestor", sha, "origin/main")
    ref = git("ls-remote", "--heads", "origin", BRANCH)
    parents = []
    previous = None
    if ref:
        parent = ref.split()[0]
        git("fetch", "--no-tags", "origin", BRANCH)
        previous = json.loads(git("show", f"{parent}:summary.json"))
        validate(previous, historical=True)
        if previous["revision"] == sha:
            print("Already published this revision")
            return
        if subprocess.run(["git", "merge-base", "--is-ancestor", sha, previous["revision"]]).returncode == 0:
            print("Keeping newer coverage")
            return
        git("merge-base", "--is-ancestor", previous["revision"], sha)
        parents = ["-p", parent]
    # report_md fully validates the incoming report before any Git writes.
    docs, pages = report["documents"], report["pages"]
    files = {"README.md": report_md(report, previous),
             "summary.json": json.dumps(report, indent=2) + "\n",
             "documents.svg": badge(sha, ("PDFs with text", percent(docs["nonempty"], docs["total"]))),
             "pages.svg": badge(sha, ("Pages with text", percent(pages["nonempty"], pages["total"]))),
             "agreement.svg": badge(sha, ("Whole PDF match", percent(docs.get("both_lines", 0), docs["nonempty"])),
                                    ("PyMuPDF chars", agreement(report["characters"]["mupdf"], "compact")),
                                    ("PDFium chars", agreement(report["characters"]["pdfium"], "compact")))}
    entries = []
    for name, content in files.items():
        blob = git("hash-object", "-w", "--stdin", data=content)
        entries.append(f"100644 blob {blob}\t{name}\n")
    tree = git("mktree", data="".join(entries))
    commit = git("-c", "user.name=github-actions[bot]", "-c",
                 "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                 "commit-tree", tree, *parents, "-m", f"Measure PDF text coverage at {sha[:12]}")
    git("push", "origin", f"{commit}:{BRANCH}")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
        print(files["README.md"], file=f)


if __name__ == "__main__":
    if os.environ["GITHUB_REF"] != "refs/heads/main":
        raise ValueError("Publish only from main")
    result = json.loads(os.environ["RESULT"])
    if result["revision"] != os.environ["EXPECTED"]:
        raise ValueError("Unexpected measured revision")
    result["run"] = int(os.environ["GITHUB_RUN_ID"])
    publish(result)
