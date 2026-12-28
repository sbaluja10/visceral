"""Offline differential checks. Only the child processes parse PDFs."""

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import resource
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from .generate import generate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCE = [sys.executable, "-I", HERE / "reference.py"]
VERSION = "6.21.4"
FIELDS = ("order", "parent", "rotation", "media_box", "crop_box", "resources", "contents")
MAX_BYTES = 16 << 20
MAX_FILES = 10000


def build(directory):
    installed = subprocess.check_output([sys.executable, "-I", "-c", "import pypdf; print(pypdf.__version__)"])
    if installed.strip() != VERSION.encode():
        raise SystemExit("install the pinned tests/requirements.txt")
    # A standalone executable needs neither the benchmark ABI nor test namespaces.
    shutil.copytree(ROOT / "src", directory / "src")
    for src in (ROOT / "package.blood", ROOT / "package.lock", HERE / "adapter.blood"):
        shutil.copy(src, directory)
    subprocess.run(["blood", "--frozen", "build", "visceral.corpus.main", "-o", "worker"],
                   cwd=directory, env={**os.environ, "BLOOD_THREADS": "1"},
                   stdout=sys.stderr, check=True)
    return [directory / "worker"]


def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if sys.platform == "linux":
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        if soft == resource.RLIM_INFINITY or soft > 512 << 20:
            resource.setrlimit(resource.RLIMIT_AS, (512 << 20, hard))


def valid_row(row):
    def identity(value):
        return (isinstance(value, list) and len(value) == 2
                and all(type(n) is int for n in value))

    def box(value):
        return (isinstance(value, list) and len(value) == 4
                and all(type(n) is int or type(n) is float and math.isfinite(n) for n in value))

    return (isinstance(row, list) and len(row) == len(FIELDS)
            and identity(row[0]) and identity(row[1]) and type(row[2]) is int
            and box(row[3]) and box(row[4]) and (row[5] is None or identity(row[5]))
            and isinstance(row[6], list) and all(identity(ref) for ref in row[6]))


def worker(command, data, timeout):
    try:
        result = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=timeout, preexec_fn=child_limits)
    except subprocess.TimeoutExpired:
        return "timeout", None
    if result.returncode:
        return "crash", None
    output = result.stdout.strip()
    if output in (b"unsupported", b"rejected", b"limit"):
        return output.decode(), None
    try:
        rows = json.loads(output)
    except (ValueError, RecursionError):
        return "protocol_error", None
    if not isinstance(rows, list) or not all(map(valid_row, rows)):
        return "protocol_error", None
    return "ok", rows


def differences(actual, expected):
    if len(actual) != len(expected):
        return ["count"]
    return [field for i, field in enumerate(FIELDS)
            if any(a[i] != b[i] for a, b in zip(actual, expected))]


def classify(blood, reference, fields):
    for failure in ("timeout", "crash", "protocol_error"):
        if blood == failure:
            return failure
        if reference == failure:
            return "reference_" + failure
    if blood != "ok":
        return blood
    if reference != "ok":
        return "reference_" + reference
    return "wrong_output" if fields else "match"


def run(cases, command, timeout, max_bytes):
    totals = Counter()
    failures = []
    pages = 0
    for case, data in cases:
        record = {"case": case}
        if isinstance(data, str):
            status = data
        elif len(data) > max_bytes:
            status = "input_limit"
        else:
            blood, actual = worker(command, data, timeout)
            reference, expected = worker(REFERENCE, data, timeout)
            fields = []
            if actual is not None and expected is not None:
                fields = differences(actual, expected)
                if not fields:
                    pages += len(actual)
            status = classify(blood, reference, fields)
            record.update(blood=blood, pypdf=reference, fields=fields)
        totals[status] += 1
        if status != "match":
            failures.append(dict(record, status=status))
    return {"documents": totals.total(), "matched_pages": pages, "totals": totals, "failures": failures}


def read_local(directory, name, limit):
    # No recursion, links, FIFOs or unbounded reads, even if an entry changes.
    try:
        if not stat.S_ISREG(os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode):
            return "input_error"
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                return "input_error"
            if info.st_size > limit:
                return "input_limit"
            return source.read(limit + 1)
    except OSError:
        return "input_error"


def local_cases(path, limit):
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        names = []
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name.lower().endswith(".pdf"):
                    if len(names) == MAX_FILES:
                        raise ValueError("too many PDF entries")
                    names.append(entry.name)
        for index, name in enumerate(sorted(names)):
            yield index, read_local(directory, name, limit)
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--directory", type=Path, help="check only immediate .pdf entries")
    mode.add_argument("--count", type=int, default=1000, help="synthetic document count (default 1000)")
    parser.add_argument("--start", type=int, default=0, help="first synthetic case number")
    parser.add_argument("--max-bytes", type=int, default=MAX_BYTES)
    parser.add_argument("--timeout", type=float, default=5, help="seconds per process")
    args = parser.parse_args()
    if not 1 <= args.count <= MAX_FILES or not 0 <= args.start <= 2**32 - args.count:
        parser.error("expected 1–10000 cases and an unsigned 32-bit starting number")
    if not 1 <= args.max_bytes <= MAX_BYTES or not 0 < args.timeout <= 60:
        parser.error("expected 1–16777216 bytes and a positive timeout up to 60 seconds")
    if args.directory and args.start:
        parser.error("--start is for generated cases")
    if args.directory:
        if os.path.islink(args.directory) or not os.path.isdir(args.directory):
            parser.error("expected a local directory, excluding symlinks")
        cases = local_cases(args.directory, args.max_bytes)
        origin = {"source": "local"}
    else:
        cases = ((i, generate(i)) for i in range(args.start, args.start + args.count))
        origin = {"source": "synthetic", "start": args.start}
    with TemporaryDirectory() as tmp:
        command = build(Path(tmp))
        try:
            report = run(cases, command, args.timeout, args.max_bytes)
        except (OSError, ValueError):
            parser.error("could not run workers or read a directory of at most 10000 PDF entries")
    report.update(origin, pypdf=VERSION, timeout=args.timeout, max_bytes=args.max_bytes)
    print(json.dumps(report, sort_keys=True))
    return 1 if report["failures"] or not report["documents"] else 0
