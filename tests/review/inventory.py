"""Cheap checks against the checkout. Leave measurements and proofs to their runners."""

import ast
from collections import Counter
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.parse import unquote, urlsplit

from benchmarks import compare

ROOT = Path(__file__).resolve().parents[2]


def markdown_lines(path):
    """The repository uses ATX headings and inline links outside code fences."""
    fence = None
    for number, line in enumerate(path.read_text().splitlines(), 1):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
        elif not fence:
            yield number, line


def anchors(path):
    names = set()
    for _, line in markdown_lines(path):
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+)", line)
        if heading:
            title = re.sub(r"\s+#+\s*$", "", heading[1]).strip().lower()
            slug = re.sub(r"[^\w -]", "", title).replace(" ", "-")
            name = slug
            index = 0
            while name in names:
                index += 1
                name = f"{slug}-{index}"
            names.add(name)
    return names


def broken_links(root):
    # Preserve path spelling on a Mac and support source archives without .git.
    targets = set()
    headings = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {"build", "__pycache__", "node_modules"}
                   and (not d.startswith(".") or d in {".agents", ".github"})]
        targets.add(Path(base))
        for name in files:
            path = Path(base) / name
            targets.add(path)
            if path.suffix == ".md":
                headings[path] = anchors(path)
    for doc in sorted(headings):
        for number, line in markdown_lines(doc):
            line = re.sub(r"`[^`]+`", "", line)
            for link in re.findall(r"(?:\]\(|^ {0,3}\[[^]]+\]:\s*)<?([^\s)>]+)", line):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                base = root if url.path.startswith("/") else doc.parent
                path = base / unquote(url.path.lstrip("/"))
                target = Path(os.path.normpath(path)) if url.path else doc
                if target not in targets or (target in headings and url.fragment
                                             and unquote(url.fragment) not in headings[target]):
                    yield f"{doc.relative_to(root)}:{number} {link}"


def check_benchmarks(root):
    # Independently enumerate declarations. compare.measure checks compiler output in CI.
    registered = Counter(compare.workloads(root).keys())
    declared = Counter()
    for path in (root / "benchmarks").rglob("*.blood"):
        source = path.read_text()
        names = re.findall(r"^\s*(?:(?:pub|priv)\s+)?fn\s+(bench_\w+)\s*\(", source, re.M)
        if names:
            namespace, = re.findall(r"^\s*namespace\s+([\w.]+)", source, re.M)
            declared.update(f"{namespace}.{name}" for name in names)
    if not declared or declared != registered:
        raise ValueError(f"Missing or duplicate benchmarks {declared - registered}, "
                         f"unexpected registrations {registered - declared}")
    return len(declared)


def python_count(selection):
    # Let unittest parse the actual Makefile arguments. Discover, but never run, the tests.
    if not selection.strip():
        raise ValueError("Missing unittest selection")
    loader = unittest.TestLoader()
    with patch.object(sys, "path", sys.path.copy()):
        program = unittest.TestProgram(module=None, argv=["unittest", *shlex.split(selection)],
                                       testLoader=loader, testRunner=Mock(), exit=False)
    if loader.errors:
        raise ValueError(f"Failed to load {selection}: {loader.errors}")
    count = program.test.countTestCases()
    if not count:
        raise ValueError(f"Empty test selection {selection}")
    return count


def make_commands(makefile, goal):
    # Use a sentinel to check that the fuzz recipe honours the requested count.
    output = subprocess.check_output(
        ["make", "-Bn", "-f", "-", goal, "PYTHON=python3", "FUZZ_CASES=97"],
        cwd=ROOT, input=makefile, text=True,
    )
    return [shlex.split(line) for line in output.splitlines() if line.startswith(("python3 ", "blood "))]


def check_blood_commands(makefile):
    """Dry-run the CI targets so omitted runners and focused filters cannot hide in recipes."""
    common = ["blood", "--frozen", "test"]
    exclusions = ["--skip-tag", "verification", "--skip-tag", "assurance"]
    # iso_tables calls winansi.check_blood. The verification report runs crosscheck.
    runners = {
        "test": ["tests/specification/iso_tables.py classifiers"],
        "fuzz": ["tests/fuzz/exhaustive.py", "tests/differential/ascii85.py",
                 "tests/differential/filter_chains.py"],
        "verify": ["tests/verification/report.py"],
    }
    for goal, scripts in runners.items():
        commands = make_commands(makefile, goal)
        for script in scripts:
            if ["python3", *script.split()] not in commands:
                raise ValueError(f"make {goal} must run {script}")
        if goal in ("test", "fuzz"):
            flags = [] if goal == "test" else ["--engine", "vm", "--fuzz", "97"]
            selected = [cmd for cmd in commands if cmd[:3] == common]
            if selected != [common + flags + exclusions]:
                raise ValueError(f"Unexpected Blood selection for make {goal}: {selected}")


def assurance_filters(source):
    # The runners pass literal flags either to subprocess or to the shared blood() helper.
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, (ast.List, ast.Call)):
            continue
        args = node.elts if isinstance(node, ast.List) else node.args
        values = [arg.value if isinstance(arg, ast.Constant) else None for arg in args]
        if "assurance" in values and "--tag" in values and "-k" in values:
            yield values[values.index("-k") + 1]


def check_assurance(tests, filters):
    # Each assurance script prepares inputs for exactly one tagged test.
    selected = []
    for selector in filters:
        matches = [test for test in tests if selector and selector in test]
        if len(matches) != 1:
            raise ValueError(f"Expected one assurance test for {selector!r}, found {matches}")
        selected.extend(matches)
    if not tests or Counter(selected) != Counter(tests):
        raise ValueError(f"Assurance tests {tests} differ from runner selections {selected}")
