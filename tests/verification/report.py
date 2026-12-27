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
    "literal": (4730, 9005),
    "operators": (1176, 2184),
    "progress": (22, 38),
    "streams": (942, 1548),
}
CONTROLS = {"comment-space", "escaped-close", "stale-operand", "retry", "count-eol", "output-overrun"}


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

    rows = re.findall(r"^MODEL (\S+) states=(\d+) transitions=(\d+) ns=(\d+)$", log, re.M)
    graphs = {name: (int(states), int(edges)) for name, states, edges, _ in rows}
    controls = re.findall(r"^WITNESS (\S+) ", log, re.M)
    if len(rows) != len(GRAPHS) or graphs != GRAPHS:
        sys.exit(f"Review model coverage. Expected {GRAPHS}, measured {graphs}")
    if sorted(controls) != sorted(CONTROLS):
        sys.exit(f"Unexpected counterexample set {controls}")

    models = {
        name: {"states": int(states), "transitions": int(edges), "runtime_ns": int(ns)}
        for name, states, edges, ns in rows
    }
    report = {"scope": "models", "models": models, "controls": controls, "command_seconds": elapsed}
    metrics.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = [
        "### Exhaustive model proofs", "",
        "Each model passed safety and liveness. Parser refinement remains pending.", "",
        "| Model | States | Transitions | Time (ms) |", "|:---|---:|---:|---:|",
    ]
    for name, states, edges, ns in rows:
        summary.append(f"| {name} | {states} | {edges} | {int(ns) / 1e6:.3f} |")
    summary.extend(["", f"Detected {len(controls)} expected counterexamples. Full command took {elapsed:.2f} s."])
    text = "\n".join(summary) + "\n"
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as output:
            output.write(text)


if __name__ == "__main__":
    run()
