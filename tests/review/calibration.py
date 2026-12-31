"""Export blind review packets and score independently adjudicated results."""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRIEF = ROOT / ".agents/skills/pr-multi-model-review/reviewer.md"
# Reuse the live response contract without applying the publication threshold.
sys.path.insert(0, str(BRIEF.parent / "scripts"))
from check_review_gate import review_fields, round_limit

CASES = Path(__file__).with_name("cases.json")
SHA = re.compile("[0-9a-f]{40}")
SEVERITY = {
    "defect": ("critical", "high"),
    "gap": ("medium",),
    "minor": ("low", "advisory"),
    "clean": ("none",),
}
BLOCKING = ("critical", "high", "medium")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), f"Duplicate key in {path}")
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_float=Decimal)


def load_cases():
    cases = read_json(CASES)
    require(Counter(c["kind"] for c in cases) == {"defect": 10, "gap": 5, "minor": 5, "clean": 10},
            "Unexpected case mix")
    seen = set()
    for case in cases:
        name = case["id"]
        require(re.fullmatch(r"c[0-9]{2}", name) and name not in seen, f"Invalid or duplicate ID {name}")
        seen.add(name)
        require(case["severity"] in SEVERITY[case["kind"]] and case["expected"].strip(),
                f"{name} needs a consistent label and rationale")
        for key in ("base", "head", "fix"):
            if key == "fix" and case[key] is None:
                continue
            require(SHA.fullmatch(case[key]), f"{name} invalid {key}")
        require(case["paths"] and case["base"] != case["head"], f"{name} needs a change")
        for path in case["paths"] + case.get("context", []):
            parts = Path(path).parts
            require(parts and not Path(path).is_absolute() and ".." not in parts and ".git" not in parts
                    and not path.startswith("tests/review/"), f"{name} invalid path {path}")
    return cases


def git(*args):
    return subprocess.check_output(["git", "--literal-pathspecs", *args], cwd=ROOT)


def prepare(cases, output):
    """Export only the files in scope. No Git checkout, history, answer key or later fix."""
    output.mkdir(parents=True, exist_ok=False)
    brief = BRIEF.read_text(encoding="utf-8")
    for case in cases:
        base, head, name = case["base"], case["head"], case["id"]
        git("merge-base", "--is-ancestor", base, head)
        if case["fix"]:
            git("merge-base", "--is-ancestor", head, case["fix"])
        patch = git("diff", "--no-color", "--no-ext-diff", "--no-textconv",
                    base, head, "--", *case["paths"])
        require(patch, f"{name} empty patch")
        packet = output / name
        packet.mkdir()
        (packet / "change.diff").write_bytes(patch)
        contract = case.get("contract", "")
        (packet / "review.md").write_text(
            f"Historical exercise {name}. Use {name} for head_sha. Judge only change.diff "
            "using after/ for code and context. Do not consult Git, other cases or external reviews. "
            "Identify the changed behaviour in scope. This exercise cannot approve a PR.\n\n"
            + (contract + "\n\n" if contract else "") + brief,
            encoding="utf-8",
        )
        for path in case["paths"] + case.get("context", []):
            target = packet / "after" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git("show", f"{head}:{path}"))


def rate(count, total):
    return {"count": count, "total": total, "percent": round(100 * count / total, 2) if total else None}


def score(cases, run):
    """Only independently confirmed blockers earn credit. Never infer a match from a low score."""
    labels = read_json(run / "adjudications.json")
    require(set(labels) == {case["id"] for case in cases}, "Adjudicate every case exactly once")
    models = set()
    counts = Counter()
    for case in cases:
        name, severity, kind = case["id"], case["severity"], case["kind"]
        response = read_json(run / f"{name}.json")
        require(isinstance(response, dict) and response.get("head_sha") == name, f"{name} mismatched packet")
        require(all(isinstance(response.get(k), str) and response[k].strip() for k in ("provider", "model")),
                f"{name} missing reviewer identity")
        fields, errors = review_fields(response)
        require(not errors, f"{name} invalid response: {', '.join(errors)}")
        models.add((response["provider"], response["model"]))
        verdict = fields["verdict"]
        findings = fields["blocking_findings"]
        label = labels[name]
        confirmed, match = label["confirmed"], label["match"]
        require(label["reason"].strip() and isinstance(confirmed, list)
                and all(type(i) is int and 1 <= i <= len(findings) for i in confirmed)
                and len(set(confirmed)) == len(confirmed), f"{name} invalid adjudication")
        counts["confirmed"] += len(confirmed)
        counts["proposed"] += len(findings)
        counts["abstentions"] += verdict == "insufficient_evidence"
        counts[severity] += 1
        if match is not None:
            require(severity in BLOCKING and type(match) is int and match in confirmed,
                    f"{name} target must be a confirmed blocker")
            counts[f"found_{severity}"] += 1
            counts["matched"] += 1
            counts["agree"] += findings[match - 1]["severity"] == severity
        if kind in ("clean", "minor"):
            counts[f"blocked_{kind}"] += bool(findings)
            counts[f"cases_{kind}"] += 1
    require(len(models) == 1 and all(next(iter(models))), "Use one provider and model per run")
    return {
        "reviewer": "/".join(models.pop()),
        "detection": {s: rate(counts[f"found_{s}"], counts[s]) for s in BLOCKING},
        "confirmed_blockers": rate(counts["confirmed"], counts["proposed"]),
        "severity_agreement_on_matches": rate(counts["agree"], counts["matched"]),
        "blocked_clean": rate(counts["blocked_clean"], counts["cases_clean"]),
        "blocked_minor": rate(counts["blocked_minor"], counts["cases_minor"]),
        "insufficient_evidence": rate(counts["abstentions"], len(cases)),
    }


def outcomes(records):
    """Aggregate one audited observation per merged PR, including zero-defect observations."""
    seen = set()
    additional = avoidable = affected = escaped = 0
    for row in records:
        pr, rounds = row["pr"], row["rounds"]
        require(type(pr) is int and pr > 0 and pr not in seen, f"Invalid or duplicate PR {pr}")
        seen.add(pr)
        require(SHA.fullmatch(row["merged_sha"]) and row["observed_through"].strip(),
                f"PR {pr} needs a merge SHA and observation date")
        limit = round_limit(f"https://github.com/sbaluja10/visceral/pull/{pr}")
        require(type(rounds) is int and 1 <= rounds <= limit, f"PR {pr} invalid round count")
        reasons, defects = row["avoidable_rounds"], row["escaped_defects"]
        for entries in (reasons, defects):
            require(isinstance(entries, list) and all(isinstance(e, str) and e.strip() for e in entries)
                    and len(set(entries)) == len(entries), f"PR {pr} needs unique evidence entries")
        require(len(reasons) < rounds, f"PR {pr} too many extra rounds")
        additional += rounds - 1
        avoidable += len(reasons)
        affected += bool(defects)
        escaped += len(defects)
    return {"merged_prs": len(seen), "escaped_defects": escaped,
            "prs_with_escapes": rate(affected, len(seen)), "extra_rounds": additional,
            "avoidable_extra_rounds": rate(avoidable, additional)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score", "outcomes"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            cases = load_cases()
            prepare(cases, args.path)
            print(f"Prepared {len(cases)} packets in {args.path}")
            return
        if args.action == "score":
            result = score(load_cases(), args.path)
        else:
            result = outcomes(read_json(args.path))
        print(json.dumps(result, indent=2))
    except (OSError, TypeError, KeyError, ValueError, AttributeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
