"""Fast local checks for the proposed branch and any pending edits."""

import os
from pathlib import Path
import shlex
import subprocess
import sys

DELIVERY_FILES = {"README.md", "AGENTS.md", "LICENSE", ".gitignore",
                  "docs/visceral-cover.png", ".github/pull_request_template.md"}
DELIVERY_AREAS = ("docs/", ".agents/skills/", ".github/workflows/", "tests/", "examples/",
                  "benchmarks/", "playground/", "python/")
DELIVERY_SUFFIXES = (".md", ".py", ".js", ".css", ".html", ".yml", ".yaml", ".go", ".rs")


def in_scope(paths):
    """A path can veto standing permission. The agent must also check semantics."""
    for path in paths:
        if not path.isprintable() or any(part in ("", ".", "..") for part in path.split("/")):
            return False
        if path in DELIVERY_FILES:
            continue
        if (not path.startswith(DELIVERY_AREAS) or not path.endswith(DELIVERY_SUFFIXES)
                or path in {"python/hatch_build.py", "playground/build.py"}):
            return False
    return bool(paths)


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args])


def changed_paths(base):
    # A worktree edit can undo a committed or staged change. Inspect each layer.
    bases = git("merge-base", "--all", "--", base, "HEAD").splitlines()
    if len(bases) != 1:
        raise ValueError(f"Expected a single merge base with {base!r}")
    start = bases[0].decode()
    head = git("rev-parse", "HEAD").decode().strip()
    print(f"Preflight from {base} ({start}) through {head} and local edits", flush=True)
    paths = set()
    for revisions in [(start, head), ("--cached", head), ()]:
        names = git("diff", "--no-renames", "--name-only", "-z", *revisions, "--")
        paths.update(names.split(b"\0"))
    paths.update(git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0"))
    return sorted(os.fsdecode(name) for name in paths if name)


def commands(paths):
    # The review gate includes the inventory, link and verification checks.
    suites = set()
    checks = set()
    python = []
    for path in paths:
        if path.startswith((".agents/skills/pr-multi-model-review/", "tests/review/")):
            checks.add(("make", "test-review-gate"))
        elif path.endswith(".md") or path in {
                "LICENSE", "docs/visceral-cover.png", ".agents/skills/pr-description/agents/openai.yaml"}:
            continue
        elif path in {"Makefile", ".gitignore", ".gitattributes"} or path.startswith(
                (".github/", "tests/ci/")):
            suites.update(("tests.ci.test_preflight", "tests.ci.test_verify_merge",
                           "tests.ci.test_fuzz", "tests.ci.test_delivery", "tests.ci.test_release"))
            if path in {".github/workflows/review.yml", ".github/review-ruleset.json"}:
                checks.add(("make", "test-review-gate"))
            if path.startswith(("tests/ci/full", "tests/ci/coverage_scope", "tests/ci/publish", "tests/ci/test_coverage",
                                "tests/ci/packages", "tests/ci/rfc_sources", ".github/workflows/full-corpus")):
                suites.update(("tests.ci.test_coverage", "tests.text_corpus.test_runner"))
        elif path.startswith(("tests/text_corpus/", "tests/corpus/")):
            suites.add("tests.text_corpus.test_runner")
            if path == "tests/text_corpus/runner.py":
                suites.add("tests.ci.test_coverage")
        elif path.startswith(("benchmarks/", ".agents/skills/pdf-benchmark/")):
            suites.add("benchmarks.test_performance")
        elif path.startswith(("playground/", "examples/", "python/")):
            if path.startswith("playground/production."):
                suites.add("tests.ci.test_release")
            if path.endswith(".js") and Path(path).is_file():
                checks.add(("node", "--check", path))
        elif path in {"package.blood", "package.lock", "tests/requirements.txt"} or path.startswith(
                ("src/", "fixtures/synthetic/", "tests/differential/", "tests/fuzz/",
                 "tests/integration/", "tests/specification/", "tests/verification/")):
            checks.update([("blood", "--frozen", "check"), ("blood", "--frozen", "lint")])
        else:
            raise ValueError(f"No preflight rule for {path!r}. Add a focused check.")
        if path.endswith(".py") and Path(path).is_file():
            python.append(path)

    if ("make", "test-review-gate") not in checks:
        suites.update(("tests.review.test_inventory", "tests.review.test_verification"))
    if python:
        checks.add((sys.executable, "-m", "py_compile", *sorted(python)))
    if suites:
        checks.add((sys.executable, "-m", "unittest", *sorted(suites)))
    return sorted(checks)


def main():
    base = os.environ.get("BASE", "origin/main")
    try:
        paths = changed_paths(base)
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        sys.exit(f"Cannot determine changes against {base!r}. Check BASE and Git history. {error}")
    try:
        print(f"{len(paths)} changed paths", flush=True)
        for path in paths:
            print(" ", shlex.quote(path), flush=True)
        for command in commands(paths):
            print("+", shlex.join(command), flush=True)
            subprocess.run(command, check=True)
        if base == "origin/main" and in_scope(paths):
            print("Delivery: non-core paths. Confirm the task and parser impact before publishing.")
        else:
            print("Delivery: explicit permission required.")
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        sys.exit(f"Preflight failed. {error}")


if __name__ == "__main__":
    main()
