"""Publish measurements only after Blood accepts all proof obligations."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from time import monotonic

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / ".reports" / "verification"
# Review changes to these exact graph sizes. Losing an input action can make
# the remaining graph easier to prove while silently reducing coverage.
GRAPHS = {
    "lexical": (775, 1543),
    "plain-tokens": (7, 1287),
    "literal": (4730, 9005),
    "operators": (1176, 2184),
    "progress": (22, 38),
    "streams": (942, 1548),
}
REFINEMENTS = {"byte-classes": (1, 256), "plain-tokens": (7, 1287)}
CONTROLS = {
    "comment-space", "escaped-close", "stale-operand", "retry", "count-eol", "output-overrun",
    "omit-percent", "split-space",
}


def measurements(log, marker, expected):
    rows = re.findall(rf"^{marker} (\S+) states=(\d+) transitions=(\d+) ns=(\d+)$", log, re.M)
    counts = {name: (int(states), int(edges)) for name, states, edges, _ in rows}
    if len(rows) != len(expected) or counts != expected:
        sys.exit(f"Review {marker} coverage. Expected {expected}, measured {counts}")
    return {
        name: {"states": int(states), "transitions": int(edges), "runtime_ns": int(ns)}
        for name, states, edges, ns in rows
    }


def run():
    REPORT.mkdir(parents=True, exist_ok=True)
    metrics = REPORT / "models.json"
    metrics.unlink(missing_ok=True)
    command = ["blood", "--frozen", "test", "--engine", "native", "--show-output", "--tag", "verification"]
    start = monotonic()
    result = subprocess.run(
        command, cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    elapsed = monotonic() - start
    log = result.stdout
    (REPORT / "witnesses.log").write_text(log, encoding="utf-8")
    print(log, end="")
    if result.returncode:
        sys.exit(result.returncode)

    models = measurements(log, "MODEL", GRAPHS)
    refinements = measurements(log, "REFINEMENT", REFINEMENTS)
    controls = re.findall(r"^WITNESS (\S+) ", log, re.M)
    if sorted(controls) != sorted(CONTROLS):
        sys.exit(f"Unexpected counterexample set {controls}")

    report = {
        "scope": "models-and-refinements", "models": models, "refinements": refinements,
        "controls": controls, "command_seconds": elapsed,
    }
    metrics.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = [
        "### Formal verification", "",
        "Models passed safety and liveness. Only the listed refinements check implementation code.", "",
        "| Scope | Component | States | Transitions | Time (ms) |", "|:---|:---|---:|---:|---:|",
    ]
    for scope, results in (("Model", models), ("Refinement", refinements)):
        for name, stats in results.items():
            summary.append(f"| {scope} | {name} | {stats['states']} | {stats['transitions']} | "
                           f"{stats['runtime_ns'] / 1e6:.3f} |")
    summary.extend(["", f"Detected {len(controls)} expected counterexamples. Full command took {elapsed:.2f} s."])
    text = "\n".join(summary) + "\n"
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as output:
            output.write(text)


if __name__ == "__main__":
    run()
