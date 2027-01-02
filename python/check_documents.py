"""Score physical pages returned by the installed CLI and Python API."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess

CASES = Path(__file__).with_name("reading_cases.json")
CHALLENGES = Path(__file__).with_name("reading_challenges.json")


def validate(cases, development=()):
    if not isinstance(cases, list) or not cases:
        raise ValueError("Empty reading panel")
    names, digests = set(), set()
    for case in cases:
        name = case["file"]
        if not name.endswith(".pdf") or Path(name).name != name or name in names:
            raise ValueError("Invalid or duplicate filename")
        for field in ("sha256", "publisher", "generator"):
            value = case[field]
            if not value or value != value.strip().lower() or value == "unknown":
                raise ValueError(f"{name} invalid {field}")
            if any(value == other[field] for other in development):
                raise ValueError(f"{name} overlaps development {field}")
        if (case["sha256"] in digests or not case["checks"]
                or type(case["pages"]) is not int or case["pages"] < 1):
            raise ValueError(f"{name} repeated PDF or missing checks")
        names.add(name)
        digests.add(case["sha256"])
        if development and case.get("known_misses"):
            raise ValueError("A holdout cannot exempt misses")
        for kind, page, target, *counts in case["checks"]:
            if counts and (kind != "row" or len(counts) != 1 or type(counts[0]) is not int or counts[0] < 1):
                raise ValueError(f"{name} invalid row count")
            if kind == "sequence":
                valid = isinstance(target, list) and len(target) >= 2 and all(
                    isinstance(t, str) and t.strip() for t in target)
            else:
                valid = kind in ("row", "title", "content") and isinstance(target, str) and target.strip()
            if not valid or type(page) is not int or not 1 <= page <= case["pages"]:
                raise ValueError(f"{name} invalid check")


def score(case, pages):
    complete = len(pages) == case["pages"] and any(p.strip() for p in pages)
    results = {"complete": complete}
    for number, (kind, page, target, *counts) in enumerate(case["checks"], 1):
        raw = pages[page - 1] if complete else ""
        text = " ".join(raw.split())
        if kind == "sequence":
            # Measure order even if words are joined. Score those spaces separately.
            compact = "".join(text.split())
            cursor = 0
            ordered = True
            for i, phrase in enumerate(target, 1):
                results[f"spacing-{number}-{i}"] = phrase in text
                token = "".join(phrase.split())
                pos = compact.find(token, cursor)
                ordered = ordered and pos >= 0
                cursor = pos + len(token)
            results[f"order-{number}"] = ordered
        elif kind == "row":
            # A substring spanning lines or glued to a label is not a complete row.
            expected = counts[0] if counts else 1
            results[f"row-{number}"] = sum(line.split() == target.split() for line in raw.splitlines()) == expected
        elif kind == "title":
            results[f"title-{number}"] = text.startswith(target)
        else:
            results[f"content-{number}"] = target in text
    return results


def extract(pdf, document):
    from visceral_pdf import ExtractionError, extract_pages

    try:
        pages = extract_pages(pdf, document=document)
    except ExtractionError:
        pages = []
    options = ["--document"] if document else []
    result = subprocess.run(["visceral", *options, "--json", "-"], input=pdf,
                            capture_output=True, timeout=40)
    if pages:
        if result.returncode or json.loads(result.stdout) != {"pages": pages}:
            raise ValueError("CLI and API disagree")
    elif result.returncode != 1 or result.stdout or not result.stderr:
        raise ValueError("Expected atomic CLI failure")
    return pages


def evaluate(directory, cases):
    report = {}
    losses = []
    for case in cases:
        name = case["file"]
        pdf = (directory / name).read_bytes()
        if sha256(pdf).hexdigest() != case["sha256"]:
            raise ValueError(f"{name} differs from the checked edition")
        scores = {mode: score(case, extract(pdf, mode == "document"))
                  for mode in ("default", "document")}
        misses = {key for key, passed in scores["document"].items() if not passed}
        allowed = set(case.get("known_misses", []))
        if not allowed <= scores["document"].keys() or "complete" in allowed:
            raise ValueError(f"{name} invalid known misses")
        losses.extend(f"{name}/{key}" for key in sorted(misses - allowed))
        report[name] = dict(publisher=case["publisher"], generator=case["generator"],
                            sha256=case["sha256"], **scores)
    return report, losses


def summary(report, mode):
    passed, total = Counter(), Counter()
    for item in report.values():
        for check, success in item[mode].items():
            kind = check.split("-")[0]
            total[kind] += 1
            passed[kind] += int(success)
    return "  ".join(f"{key} {passed[key]}/{count}" for key, count in total.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    panel = parser.add_mutually_exclusive_group()
    panel.add_argument("--holdout", type=Path, help="frozen manifest with separate publishers and generators")
    panel.add_argument("--challenges", action="store_true", help="replay previously observed holdout failures")
    parser.add_argument("--report", type=Path, help="save outcomes without extracted text")
    args = parser.parse_args()
    manifest = args.holdout or (CHALLENGES if args.challenges else CASES)
    data = manifest.read_bytes()
    cases = json.loads(data)
    prior = json.loads(CASES.read_bytes()) + json.loads(CHALLENGES.read_bytes()) if args.holdout else []
    validate(cases, prior)
    report, losses = evaluate(args.directory, cases)
    for mode in ("default", "document"):
        print(mode, summary(report, mode))
    for field in ("publisher", "generator"):
        for group in sorted({item[field] for item in report.values()}):
            subset = {name: item for name, item in report.items() if item[field] == group}
            print("document", field, group, summary(subset, "document"))
    for name, item in report.items():
        misses = [key for key, passed in item["document"].items() if not passed]
        if misses:
            print(name, "document misses", *misses)
    if args.report:
        args.report.write_text(json.dumps(dict(manifest=sha256(data).hexdigest(), files=report,
                                               failures=losses), indent=2) + "\n")
    if losses:
        raise SystemExit("Failed required document checks " + ", ".join(losses))


if __name__ == "__main__":
    main()
