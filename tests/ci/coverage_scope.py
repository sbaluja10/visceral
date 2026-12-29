"""Select full-corpus work from the exact Git trees, without a changed-file API limit."""
import os
import subprocess

INPUTS = {
    "package.blood", "package.lock", "benchmarks/documents/requirements.txt",
    "tests/ci/__init__.py", "tests/ci/full_corpus.py", "tests/ci/full_inputs.py",
    "tests/ci/full-requirements.txt", "tests/ci/full_characters.py",
    "tests/ci/full_truth.py", "tests/ci/rfc_sources.json",
    "tests/ci/packages.json", "tests/ci/publish.py", "tests/ci/coverage_scope.py",
    "tests/corpus/generate.py", "tests/corpus/runner.py", ".github/workflows/full-corpus.yml",
}


def relevant(path):
    return (path in INPUTS or path.startswith(("src/", ".github/actions/blood/", "fixtures/synthetic/"))
            or (path.startswith("tests/text_corpus/") and not path.endswith(".md")))


def needs_measurement(revision, before):
    # A manual retry has no push baseline and always runs.
    if not before:
        return True
    try:
        changes = subprocess.check_output(
            ["git", "diff", "--no-renames", "--name-only", "-z", before, revision, "--"])
    except subprocess.CalledProcessError:
        print("Base unavailable. Measuring the full corpus.")
        return True
    # Include both sides of moves and preserve newlines in paths.
    return any(relevant(os.fsdecode(path)) for path in changes.split(b"\0") if path)


if __name__ == "__main__":
    run = needs_measurement(os.environ["EXPECTED"], os.environ["BEFORE"])
    print("Measuring full corpus" if run else "No changes to full-corpus inputs")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"measure={str(run).lower()}", file=output)
