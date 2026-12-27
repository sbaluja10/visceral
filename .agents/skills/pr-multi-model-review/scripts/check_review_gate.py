#!/usr/bin/env python3
"""Validate Visceral's mandatory 3-model PR review gate and render a summary."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

THRESHOLD = 9.5
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")

REQUIRED_PANEL: dict[tuple[str, str], str] = {
    ("codex", "gpt-6.3-astra"): "Astra",
    ("antigravity", "gemini-4-neon"): "Neon",
    ("antigravity", "claude-opus-5-5"): "Opus (Antigravity)",
}


def _is_valid_sha40(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA40_RE.match(value.strip().lower()))


def _normalize_sha(value: str) -> str:
    return value.strip().lower()


def _escape_md_cell(text: str) -> str:
    return " ".join(text.replace("|", "\\|").splitlines()).strip()


def _load_payload(path: Path) -> tuple[list[dict[str, Any]], int | None, str | None]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        reviews = raw
        round_num = None
        pr_ref = None
    elif isinstance(raw, dict):
        reviews = raw.get("reviews")
        round_num = raw.get("round")
        pr_ref = raw.get("pr")
    else:
        raise ValueError("Input JSON must be a list of reviews or an object with 'reviews'.")

    if not isinstance(reviews, list) or not all(isinstance(r, dict) for r in reviews):
        raise ValueError("'reviews' must be a list of JSON objects.")
    if round_num is not None and (isinstance(round_num, bool) or not isinstance(round_num, int) or round_num < 1):
        raise ValueError("'round' must be a positive integer when provided.")
    if pr_ref is not None and not isinstance(pr_ref, str):
        raise ValueError("'pr' must be a string when provided.")

    return reviews, round_num, pr_ref


def evaluate_gate(
    reviews: list[dict[str, Any]],
    expected_head_sha: str,
) -> dict[str, Any]:
    """Validate all reviewer verdicts against Visceral's PR review gate."""
    if not _is_valid_sha40(expected_head_sha):
        raise ValueError(f"Expected a 40-character hex commit SHA for --head-sha, got: {expected_head_sha!r}")

    target_sha = _normalize_sha(expected_head_sha)
    errors: list[str] = []
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    evaluated: list[dict[str, Any]] = []

    for idx, review in enumerate(reviews):
        provider = review.get("provider")
        model = review.get("model")
        if not isinstance(provider, str) or not provider.strip():
            errors.append(f"Review #{idx + 1}: missing or invalid 'provider'.")
            continue
        if not isinstance(model, str) or not model.strip():
            errors.append(f"Review #{idx + 1}: missing or invalid 'model'.")
            continue

        provider = provider.strip()
        model = model.strip()
        key = (provider, model)

        if provider == "claudeAgent":
            errors.append(
                f"Review #{idx + 1} ({provider}/{model}): 'claudeAgent' is disallowed; "
                "route Opus through provider 'antigravity' with model 'claude-opus-5-5'."
            )

        if key in seen:
            errors.append(f"Duplicate review entry for {provider}/{model}.")
            continue
        seen[key] = review

        label = REQUIRED_PANEL.get(key, f"{model} ({provider})")
        review_errors: list[str] = []

        head_sha = review.get("head_sha")
        if not _is_valid_sha40(head_sha):
            review_errors.append(f"invalid or non-40-char head_sha {head_sha!r}")
        elif _normalize_sha(head_sha) != target_sha:
            review_errors.append(f"stale head_sha {_normalize_sha(head_sha)[:12]} != {target_sha[:12]}")

        verdict = review.get("verdict")
        if verdict not in ("approve", "changes_requested"):
            review_errors.append(f"invalid verdict {verdict!r} (expected 'approve' or 'changes_requested')")
        elif verdict != "approve":
            review_errors.append(f"verdict is {verdict!r}")

        confidence = review.get("confidence")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or math.isnan(confidence)
            or math.isinf(confidence)
        ):
            review_errors.append(f"invalid confidence {confidence!r}")
            confidence_val: float | None = None
        else:
            confidence_val = float(confidence)
            if confidence_val < 0.0 or confidence_val > 10.0:
                review_errors.append(f"confidence {confidence_val:.1f} out of [0.0, 10.0]")
            elif confidence_val < THRESHOLD:
                review_errors.append(f"confidence {confidence_val:.1f} < {THRESHOLD:.1f}")

        blocking = review.get("blocking_findings")
        if not isinstance(blocking, list):
            review_errors.append("'blocking_findings' must be a list")
            blocking_list: list[Any] = []
        else:
            blocking_list = blocking
            if len(blocking_list) > 0:
                review_errors.append(f"{len(blocking_list)} blocking finding(s)")

        notes = review.get("non_blocking_notes", [])
        if not isinstance(notes, list):
            review_errors.append("'non_blocking_notes' must be a list when provided")
            notes_list: list[str] = []
        else:
            notes_list = [str(n) for n in notes]

        summary = review.get("summary", "")
        if not isinstance(summary, str):
            review_errors.append("'summary' must be a string")
            summary = ""

        if review_errors:
            errors.append(f"{label} ({provider}/{model}): " + "; ".join(review_errors))

        evaluated.append(
            {
                "label": label,
                "provider": provider,
                "model": model,
                "required": key in REQUIRED_PANEL,
                "head_sha": _normalize_sha(head_sha) if _is_valid_sha40(head_sha) else str(head_sha),
                "verdict": verdict,
                "confidence": confidence_val,
                "blocking_findings": blocking_list,
                "non_blocking_notes": notes_list,
                "summary": summary.strip(),
                "passed": len(review_errors) == 0 and provider != "claudeAgent",
            }
        )

    missing_seats = [
        f"{label} ({provider}/{model})"
        for (provider, model), label in REQUIRED_PANEL.items()
        if (provider, model) not in seen
    ]
    for seat in missing_seats:
        errors.append(f"Missing required reviewer: {seat}.")

    # Order required seats canonically, followed by any additional reviewers.
    panel_order = list(REQUIRED_PANEL.keys())
    evaluated.sort(
        key=lambda r: (
            0 if (r["provider"], r["model"]) in REQUIRED_PANEL else 1,
            panel_order.index((r["provider"], r["model"]))
            if (r["provider"], r["model"]) in REQUIRED_PANEL
            else 999,
            r["provider"],
            r["model"],
        )
    )

    return {
        "passed": len(errors) == 0,
        "threshold": THRESHOLD,
        "head_sha": target_sha,
        "required_panel_size": len(REQUIRED_PANEL),
        "reviews": evaluated,
        "missing_seats": missing_seats,
        "errors": errors,
    }


def render_markdown(
    result: dict[str, Any],
    *,
    round_num: int | None = None,
    pr_ref: str | None = None,
) -> str:
    status_text = "PASSED" if result["passed"] else "FAILED"
    lines: list[str] = [
        f"## Multi-Model PR Review Gate: {status_text}",
        "",
        f"- **Commit SHA**: `{result['head_sha']}`",
        f"- **Threshold**: `{result['threshold']:.1f} / 10.0` (all 3 required models, zero blocking findings)",
    ]
    if round_num is not None:
        lines.append(f"- **Round**: `{round_num}`")
    if pr_ref:
        lines.append(f"- **PR**: {pr_ref}")

    lines.extend(
        [
            "",
            "| Seat | Provider / Model | Confidence | Verdict | Blocking Findings | Status |",
            "| --- | --- | ---: | --- | ---: | --- |",
        ]
    )

    for r in result["reviews"]:
        conf_str = f"{r['confidence']:.1f} / 10" if r["confidence"] is not None else "invalid"
        verdict_str = _escape_md_cell(str(r["verdict"]))
        status_cell = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {_escape_md_cell(r['label'])} "
            f"| `{_escape_md_cell(r['provider'])}` / `{_escape_md_cell(r['model'])}` "
            f"| {conf_str} "
            f"| `{verdict_str}` "
            f"| {len(r['blocking_findings'])} "
            f"| {status_cell} |"
        )

    for seat in result["missing_seats"]:
        lines.append(f"| {_escape_md_cell(seat)} | missing | — | `missing` | — | FAIL |")

    lines.append("")
    lines.append("### Reviewer Notes")
    lines.append("")
    for r in result["reviews"]:
        summary = r["summary"] or "No summary provided."
        lines.append(f"- **{r['label']}** (`{r['provider']}/{r['model']}`): {summary}")
        for finding in r["blocking_findings"]:
            if isinstance(finding, dict):
                loc = finding.get("location", "unknown")
                sev = finding.get("severity", "unspecified")
                issue = finding.get("issue", "")
                fix = finding.get("suggested_fix", "")
                detail = f"[{sev}] `{loc}`: {issue}"
                if fix:
                    detail += f" — Suggested fix: {fix}"
                lines.append(f"  - Blocking: {detail}")
            else:
                lines.append(f"  - Blocking: {finding}")
        for note in r["non_blocking_notes"]:
            lines.append(f"  - Note: {note}")

    if result["errors"]:
        lines.append("")
        lines.append("### Gate Failures")
        lines.append("")
        for err in result["errors"]:
            lines.append(f"- {err}")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Visceral's 3-model PR review gate (>= 9.5/10)."
    )
    parser.add_argument(
        "--head-sha",
        required=True,
        help="Exact 40-character git commit SHA currently pushed to the PR branch.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to JSON file containing reviewer outputs.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=None,
        help="Optional path to write the Markdown PR review summary comment.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit full evaluation result as JSON to stdout.",
    )
    args = parser.parse_args(argv)

    try:
        reviews, round_num, pr_ref = _load_payload(args.input)
        result = evaluate_gate(reviews, args.head_sha)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    markdown = render_markdown(result, round_num=round_num, pr_ref=pr_ref)
    if args.markdown_out is not None:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(markdown, encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(markdown, end="")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
