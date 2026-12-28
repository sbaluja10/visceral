"""Compare complete ordered Unicode page strings on a stable public panel."""

from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess

from ..corpus.runner import child_limits
from . import inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCES = ("mupdf", "pdfium")
MODES = ("raw", "lines", "compact")
COMPLETE = {"nonempty", "blank"}
FATAL = {"timeout", "crash", "protocol_error"}


def build(source, directory, *, tagged):
    shutil.copytree(source / "src", directory / "src")
    for name in ("package.blood", "package.lock"):
        shutil.copy(source / name, directory)
    code = (HERE / "adapter.blood.in").read_text()
    limits = ".{ document: .{ allow_compact_object_zero: true } }" if tagged else ".{}"
    code = code.replace("@LIMITS@", limits).replace("@EXTRACT@", "extract_tagged" if tagged else "extract")
    (directory / "adapter.blood").write_text(code)
    subprocess.run(["blood", "--frozen", "build", "visceral.text_corpus.main",
                    "--release", "-o", "worker"], cwd=directory, check=True,
                   env={**os.environ, "BLOOD_THREADS": "1"})
    return directory / "worker"


def describe(pages):
    def digest(strings):
        return sha256(json.dumps(strings, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

    if not pages:
        raise ValueError("expected at least one page")
    compact = ["".join(p.split()) for p in pages]
    lines = [p.replace("\r", "").replace("\n", "") for p in pages]
    return dict(status="nonempty" if any(compact) else "blank", pages=len(pages), done=len(pages),
                raw=digest(pages), lines=digest(lines), compact=digest(compact))


def worker(command, data, timeout=5):
    try:
        proc = subprocess.run([command], input=data, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=timeout, preexec_fn=child_limits)
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    if proc.returncode:
        return {"status": "crash", "exit": proc.returncode}
    try:
        if proc.stdout.startswith(b"["):
            rows = json.loads(proc.stdout)
            if not isinstance(rows, list) or any(not isinstance(p, list) for p in rows):
                raise ValueError
            if any(type(c) is not int for p in rows for c in p):
                raise ValueError
            return describe(["".join(map(chr, p)) for p in rows])
        status, total, done = proc.stdout.decode("ascii").split()
        if ((status in {"open", "empty"} and total == done == "0")
                or (status in {"decode", "extract", "mapping"} and 0 <= int(done) < int(total))):
            return dict(status=status, pages=int(total), done=int(done))
    except (ValueError, OverflowError, RecursionError):
        pass
    return {"status": "protocol_error"}


def references(data):
    import pymupdf
    import pypdfium2

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        mupdf = describe([p.get_text("text", sort=False) for p in doc])
    strings = []
    with pypdfium2.PdfDocument(data) as doc:
        for page in doc:
            try:
                text = page.get_textpage()
                try:
                    strings.append(text.get_text_bounded(errors="strict"))
                finally:
                    text.close()
            finally:
                page.close()
    return {"mupdf": mupdf, "pdfium": describe(strings)}


def agreements(result, refs):
    if result["status"] != "nonempty":
        return set()
    return {f"{name}_{key}" for name, ref in refs.items() for key in MODES
            if result[key] == ref[key]}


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
    if all(new["status"] != r["status"] for r in refs.values()):
        return "wrong_blank_status"
    if old["status"] not in COMPLETE:
        return "new_document"
    left, right = agreements(old, refs), agreements(new, refs)
    if left - right:
        return "lost_agreement"
    if old["raw"] == new["raw"]:
        return "unchanged"
    if right - left:
        return "better_agreement"
    return "changed_text"


FAILURES = {"worker_failure", "wrong_page_count", "wrong_blank_status", "lost_document",
            "lost_pages", "lost_agreement", "changed_text"}


def evaluate(directory, before, after):
    if version("pymupdf") != "1.26.7" or version("pypdfium2") != "5.16.1":
        raise RuntimeError("install the pinned benchmarks/documents/requirements.txt")
    rows = []
    for case in inputs.panel():
        data = inputs.read(directory, case)
        refs = references(data)
        old, new = worker(before, data), worker(after, data)
        rows.append(dict(case, base=old, head=new, **refs, change=compare(old, new, refs)))
    return rows


def counts(rows, side):
    result = Counter()
    for r in rows:
        item = r[side]
        result[item["status"] if item["status"] in COMPLETE else "failed"] += 1
        result["completed_pages"] += item.get("done", 0)
        matches = agreements(item, {e: r[e] for e in REFERENCES})
        result.update(matches)
        for mode in MODES:
            if all(f"{e}_{mode}" in matches for e in REFERENCES):
                result["both_" + mode] += 1
    return result
