"""Publish measurements only after Blood accepts all proof obligations."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from time import monotonic

from crosscheck import crosscheck

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / ".reports" / "verification"
# Review changes to these exact graph sizes. Losing an input action can make
# the remaining graph easier to prove while silently reducing coverage.
GRAPHS = {
    "winansi": (257, 512),
    "ascii85": (2634, 5058),
    "filter-chains": (271, 540),
    "png": (769, 1536),
    "objects": (217, 432),
    "tounicode": (2441, 4852),
    "page-objects": (145, 288),
    "page-text": (2634, 5266),
    "invocation": (75, 148),
    "flate-lf": (673, 1344),
    "file-reader": (337, 672),
    "page-tree": (257, 512),
    "extraction": (406, 810),
    "text-runs": (325, 648),
    "lexical": (775, 1543),
    "plain-tokens": (7, 1287),
    "content": (1168, 1638),
    "pipeline": (1995, 2775),
    "profiles": (241, 480),
    "dashes": (2041, 4080),
    "literal": (4730, 9005),
    "numbers": (9447, 18777),
    "xref": (1801, 3600),
    "document": (2151, 4300),
    "names": (14916, 28958),
    "hex-strings": (11369, 22680),
    "operators": (1176, 2184),
    "graphics": (1290, 13886),
    "marked": (19, 100),
    "compatibility": (133, 727),
    "paths": (1782, 27361),
    "colour-spaces": (2625, 40375),
    "progress": (22, 38),
    "streams": (942, 1548),
    "tj-arrays": (937, 1872),
    "resolver": (491, 970),
    "object-streams": (961, 1920),
    "xref-streams": (833, 1664),
    "packed-lookup": (121, 240),
    "indexed-streams": (161, 320),
    "page-fonts": (385, 768),
    "xobjects": (85, 168),
}
REFINEMENTS = {
    "winansi": (1, 256),
    "ascii85": (1, 2425),
    "filter-chains": (1, 270),
    "png": (1, 768),
    "objects": (1, 216),
    "tounicode": (1, 2412),
    "page-objects": (1, 144),
    "page-text": (1, 2633),
    "invocation": (1, 74),
    "flate-lf": (1, 672),
    "file-reader": (1, 336),
    "page-tree": (1, 256),
    "extraction": (1, 405),
    "text-runs": (1, 324),
    "byte-classes": (1, 256),
    "boundary-step": (4, 772),
    "plain-tokens": (7, 1287),
    "content": (1168, 1638),
    "pipeline": (1995, 2775),
    "profiles": (241, 480),
    "dashes": (2041, 4080),
    "numbers": (1, 9331),
    "literal-step": (230, 4505),
    "names": (1, 14043),
    "hex-strings": (1, 11312),
    "streams": (1, 576),
    "resolver": (1, 480),
    "object-streams": (1, 960),
    "xref-streams": (1, 832),
    "packed-lookup": (1, 120),
    "indexed-streams": (1, 160),
    "page-fonts": (1, 384),
    "xobjects": (1, 84),
    "instructions": (170, 1178),
    "xref": (1, 1800),
    "document": (1, 2150),
    "tj-arrays": (1, 936),
    "graphics": (1290, 13886),
    "marked": (19, 100),
    "compatibility": (133, 727),
    "paths": (1782, 27361),
    "colour-spaces": (8449, 46199),
}
CONTROLS = {
    "win-del", "fold-nbsp",
    "ignore-group-cap", "short-count",
    "uncapped-intermediate", "reverse-filters",
    "ignore-above", "ignore-selector",
    "forget-null-key", "split-reference",
    "disabled-byte-map", "disabled-scalar-map", "ignore-byte-order", "check-first-only",
    "erase-width", "strip-zero", "loose-empty-end", "ignore-strict", "emit-surrogate", "ignore-identity",
    "partial-cid-info", "ignore-header", "join-font-path", "force-font-path",
    "large-block", "force-capacity",
    "loose-resource", "ignore-wrapper",
    "drop-array-origin", "swap-content-refs",
    "eager-program", "ignore-program-gap", "overwrite-hit", "skip-outside-name", "ignore-gaps", "use-strict-page", "fill-map-gap", "truncate-ligature", "skip-named", "lose-named", "repeat-replacement", "discard-replacement",
    "reverse-whole-scope", "ignore-reversed", "include-all-clips", "cover-excluded-clip",
    "cid-as-unicode", "ignore-cid",
    "force-standard", "ignore-standard", "confuse-faces", "ignore-symbolic",
    "strip-subset", "reject-indirect-name",
    "force-descriptor", "ignore-descriptor-option",
    "trust-dot-code", "drop-compact-dot", "trust-dot-name", "drop-dot",
    "ignore-sibling", "drop-cork",
    "ignore-pixel", "drop-ts",
    "inherit-unknown", "ignore-differences", "accept-duplicate-program", "plain-space", "skip-program",
    "guess-dingbat", "skip-dingbat", "collapse-pair", "shorten-triple",
    "second-encoding", "skip-pfa", "add-shaft", "swap-arc",
    "swap-sign", "skip-sign", "keep-currency", "drop-euro", "upright-sign", "skip-recipe",
    "guess-extension", "skip-bend",
    "trust-comment", "skip-commented",
    "reject-tt-roman", "drop-tt-roman", "mac-euro", "mac-not-equal",
    "trust-state", "clear-state",
    "trust-extender", "lose-stroke",
    "whole-arrow", "reverse-tack", "bare-head", "plain-j",
    "plain-h", "drop-planck", "whole-paren", "drop-extension",
    "binary-union", "drop-delimiter",
    "trust-original", "drop-subset", "trust-cff-face", "drop-cmex",
    "ignore-placement", "drop-assembly", "global-pointer", "drop-pointer", "trust-gap-pointer", "drop-gap-pointer",
    "cff-gid", "cff-string", "trust-winansi", "drop-confirmed",
    "clip-type3", "drop-type3", "guess-numeric", "inherit-type3", "paint-empty", "clip-empty", "hide-shading", "reverse-shaded-clip",
    "suppress-repeat", "leak-form-font", "paint-form-adjustment", "split-form-coverage",
    "outer-cr", "drop-flate-lf", "require-form-gap", "skip-adjacent-form",
    "two-separators", "admit-bare-cr",
    "reset-page-budget", "drop-page-source", "reject-null-file", "ignore-external-file",
    "leak-rotation", "swap-pages", "deduplicate-kids", "reject-sibling",
    "infer-space", "reuse-font",
    "retain-inner-font", "merge-runs", "join-fragments", "truncate-pair",
    "comment-space", "resume-comment", "infinite-input", "escaped-close", "keep-emit",
    "stale-operand", "lose-font", "retry", "count-eol", "output-overrun", "reset-written",
    "omit-percent", "drop-before-percent", "accept-unclosed", "split-space",
    "reuse-generation", "short-object",
    "ignore-member-id", "body-relative", "reject-member-space", "include-member-space",
    "flatten-xref", "lose-xref-index", "keep-xref", "count-ignored-xref",
    "old-packed-row", "wrong-packed-slot", "forget-free-origin", "skip-sparse-owner",
    "compact-xref-link", "normalize-xref-head",
    "search-payload", "drop-encoded-range", "pack-mask", "omit-mask-tail",
    "drop-used-space", "widen-split-space",
    "font-extra-gap", "ignore-font-eol", "alias-space", "keep-range-padding",
    "cache-by-name", "wrong-font-id", "repair-composite", "force-font-recovery",
    "reuse-xobject", "include-endstream", "discount-page-owner",
    "drop-adjustment", "skip-bracket",
    "split-dictionary", "reverse-dictionary", "drop-first", "reverse-operands",
    "two-slots", "force-text",
    "zero-pattern", "lose-phase-sign",
    "number-prefix", "lose-real-zero", "integer-for-real", "repeat-lf",
    "unchecked-flush", "extra-flate-byte", "swap-operands",
    "accept-name-nul", "consume-name-slash",
    "hex-left-pad", "hex-overread",
    "reuse-retired", "drop-free-link", "split-row-crlf", "reject-trailer-gap",
    "resurrect", "old-address", "trust-self", "drop-self", "implicit-compact", "ignore-compact",
    "rewrite-zero", "ignore-linked-zero",
    "latest-links", "reject-links", "trust-split", "lose-main", "omit-main-self", "lose-front-self",
    "accept-nearby", "ignore-row-start", "reuse-hidden", "lose-hidden", "reject-null-info", "reject-absent-info",
    "trust-base", "skip-save", "trust-owner", "skip-omitted", "reuse-gap", "skip-sparse-save",
    "open-mark", "drop-mark", "push-point", "drop-point",
    "open-compat", "drop-show",
    "accept-pending-clip", "swap-dimensions", "discard-in-text", "omit-discard",
    "reject-empty-stroke", "discard-stroke",
    "close-empty-path", "colour-ends-path", "discard-leading-clip",
    "omit-empty-fill", "omit-leading-clip", "omit-path-colour",
    "short-cmyk", "swap-inks", "swap-channel", "leak-font", "swap-translation", "overlap-seventh",
    "stale-gs-font", "omit-gs", "sh-in-text", "omit-sh",
    "leak-space", "swap-space",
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

    # An incomplete walk must be rejected, never counted as a counterexample.
    refusals = re.findall(r"^REFUSED (.+)$", log, re.M)
    if refusals != ["state-limit states=100 reason=MaxStates liveness=IncompleteSpace"]:
        sys.exit(f"Unexpected proof refusals {refusals}")

    faults = re.findall(r"^CLASSIFIER faulty-outputs=(\d+)$", log, re.M)
    if faults != ["1792"]:
        sys.exit(f"Unexpected classifier fault coverage {faults}")
    replays = re.findall(r"^SCANNER pair-replays=(\d+)$", log, re.M)
    if replays != ["196608"]:
        sys.exit(f"Unexpected scanner replay coverage {replays}")
    releases = crosscheck(ROOT, GRAPHS)
    elapsed = monotonic() - start
    report = {
        "scope": "models-and-refinements", "models": models, "refinements": refinements,
        "classifier_faults": int(faults[0]), "scanner_pair_replays": int(replays[0]),
        "release_checks": releases,
        "controls": controls, "refusals": refusals, "command_seconds": elapsed,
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
    summary.extend(["", f"Matched {len(controls)} named counterexamples and rejected the incomplete "
                    f"100-state walk. Detected all {faults[0]} incorrect classifier outputs, including the "
                    f"named percent fault. Checked scanner ranges on {replays[0]} byte-pair replays. "
                    f"Independent traversal checked {sum(releases.values())} "
                    f"Release actions and termination. Full command took {elapsed:.2f} s."])
    text = "\n".join(summary) + "\n"
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as output:
            output.write(text)


if __name__ == "__main__":
    run()
