#!/usr/bin/env python3
"""Validate Visceral's Astra PR review and render a summary."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

THRESHOLD = Decimal("9.5")
MIN_READINESS = Decimal("0.0")
MAX_READINESS = Decimal("10.0")
MAX_ROUNDS = 3
MAX_SAFE_ROUND_VALUE = Decimal("1000000")
MAX_SAFE_JSON_INT = Decimal("1000000000000000000")

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
PR_NUM_RE = re.compile(r"^#[1-9][0-9]*$")
MENTION_RE = re.compile(r"@(?=[A-Za-z0-9_-])")
MD_SPECIAL_RE = re.compile(r"([\\`*_\[\]()<>#|~])")
BACKTICK_RUN_RE = re.compile(r"`+")

ASTRA = ("codex", "gpt-6.3-astra")


def round_limit(pr_ref: str | None) -> int:
    """Apply maintainer-approved extensions only to their exact PR URLs."""
    if pr_ref == "https://github.com/sbaluja10/visceral/pull/97":
        return 9
    if pr_ref == "https://github.com/sbaluja10/visceral/pull/108":
        return 4
    if pr_ref == "https://github.com/sbaluja10/visceral/pull/113":
        return 6
    return MAX_ROUNDS


def _is_valid_sha40(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA40_RE.match(value.strip().lower()))


def _normalize_sha(value: str) -> str:
    return value.strip().lower()


def _collapse_single_line(text: str) -> str:
    cleaned = text.replace("\u2028", " ").replace("\u2029", " ")
    return " ".join(cleaned.split())


def _neutralize_mentions(text: str) -> str:
    return MENTION_RE.sub("@\u200b", text)


def _escape_md_inline(text: str) -> str:
    """Render untrusted text safely as single-line literal Markdown/GFM text."""
    single = _neutralize_mentions(_collapse_single_line(text))
    # Escape backslashes and Markdown/HTML structural punctuation; convert < and > to entities
    # so HTML tags and <!-- comments --> can never be parsed by GFM.
    single = single.replace("&", "&amp;")
    single = single.replace("<", "&lt;").replace(">", "&gt;")
    single = MD_SPECIAL_RE.sub(r"\\\1", single)
    return single


def _md_code_span(text: str, *, in_table: bool = False) -> str:
    """Wrap untrusted single-line text in a CommonMark/GFM-safe inline code span."""
    single = _neutralize_mentions(_collapse_single_line(text))
    if not single:
        return "`(empty)`"
    if in_table:
        # In GFM tables, unescaped '|' splits columns even inside code spans;
        # doubling backslashes guarantees an odd number of backslashes precedes every '|'.
        single = single.replace("\\", "\\\\").replace("|", "\\|")
    runs = BACKTICK_RUN_RE.findall(single)
    fence = "`" * (max((len(r) for r in runs), default=0) + 1)
    if single.startswith("`") or single.endswith("`") or (single.startswith(" ") and single.endswith(" ") and single.strip()):
        return f"{fence} {single} {fence}"
    return f"{fence}{single}{fence}"


def _validate_pr_ref(pr_ref: Any) -> str | None:
    if pr_ref is None:
        return None
    if not isinstance(pr_ref, str):
        raise ValueError("'pr' must be a string when provided.")
    trimmed = pr_ref.strip()
    if not trimmed:
        raise ValueError("'pr' must be non-empty when provided.")
    if any(ch.isspace() or ord(ch) < 0x20 or ch in "<>[]()\"'`|@\\" for ch in trimmed):
        raise ValueError("'pr' contains disallowed characters; expected an https:// URL or '#<number>'.")
    if PR_NUM_RE.match(trimmed):
        return trimmed
    parsed = urlparse(trimmed)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("'pr' must be an https:// URL or '#<number>'.")
    return trimmed


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON object key: {key!r}.")
        obj[key] = value
    return obj


def _reject_non_finite_constant(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant is not allowed: {token!r}.")


def _is_exact_multiple_of_power10(value: Decimal, min_exponent: int) -> bool:
    """Return True iff finite Decimal `value` has no nonzero digits below 10**min_exponent.

    Uses `as_tuple()` directly so the check is exact and independent of the active
    Decimal context precision (never rounds inputs with >28 significant digits).
    """
    if not value.is_finite():
        return False
    t = value.as_tuple()
    exp = t.exponent
    assert isinstance(exp, int)
    if exp >= min_exponent:
        return True
    extra_digits = min_exponent - exp
    digits = t.digits
    if extra_digits >= len(digits):
        return all(d == 0 for d in digits)
    return all(d == 0 for d in digits[-extra_digits:])


def _is_exact_integer(value: Decimal) -> bool:
    return _is_exact_multiple_of_power10(value, 0)


def _is_one_decimal_place(value: Decimal) -> bool:
    return _is_exact_multiple_of_power10(value, -1)


def _format_decimal_exact(value: Decimal) -> str:
    if not value.is_finite():
        return str(value)
    if abs(value.adjusted()) <= 9:
        text = format(value, "f")
    else:
        text = format(value, ".3e")
    if len(text) > 36:
        return text[:33] + "..."
    return text


def _to_json_safe(value: Any) -> Any:
    """Recursively normalize parsed values (including Decimals) for json.dumps()."""
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        if -10**18 <= value <= 10**18:
            return value
        return str(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            return str(value)
        if _is_exact_integer(value) and -MAX_SAFE_JSON_INT <= value <= MAX_SAFE_JSON_INT:
            return int(value)
        if MIN_READINESS <= value <= MAX_READINESS and _is_one_decimal_place(value):
            return float(value)
        return _format_decimal_exact(value)
    if isinstance(value, list):
        return [_to_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_to_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    return str(value)


def _parse_readiness(value: Any) -> tuple[Decimal | None, list[str]]:
    """Parse and validate readiness strictly in [0.0, 10.0] with <= 1 decimal place."""
    if isinstance(value, bool):
        return None, [f"invalid readiness {value!r}"]

    dec: Decimal
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            return None, [f"invalid readiness {value!r}"]
        dec = Decimal(str(value))
    else:
        return None, [f"invalid readiness {value!r}"]

    if not dec.is_finite():
        return None, [f"invalid readiness {value!r}"]

    if dec < MIN_READINESS or dec > MAX_READINESS:
        return None, [f"readiness {_format_decimal_exact(dec)} out of [0.0, 10.0]"]

    if not _is_one_decimal_place(dec):
        return dec, [f"readiness {_format_decimal_exact(dec)} must have at most one decimal place"]

    return dec, []


def _format_readiness_cell(value: Decimal | None) -> str:
    if value is None:
        return "invalid"
    if MIN_READINESS <= value <= MAX_READINESS and _is_one_decimal_place(value):
        return f"{value:.1f} / 10"
    return f"{_format_decimal_exact(value)} / 10"


def _parse_round_value(round_raw: Any) -> int:
    if round_raw is None or isinstance(round_raw, bool):
        raise ValueError("'round' is required and must be a positive integer.")
    if isinstance(round_raw, Decimal):
        if not round_raw.is_finite() or not _is_exact_integer(round_raw) or round_raw < Decimal("1"):
            raise ValueError("'round' must be a positive integer.")
        if round_raw > MAX_SAFE_ROUND_VALUE:
            raise ValueError(
                f"'round' ({_format_decimal_exact(round_raw)}) exceeds safe bounds."
            )
        return int(round_raw)
    if isinstance(round_raw, int):
        if round_raw < 1:
            raise ValueError("'round' must be a positive integer.")
        if round_raw > int(MAX_SAFE_ROUND_VALUE):
            raise ValueError("'round' exceeds safe bounds.")
        return round_raw
    raise ValueError("'round' must be a positive integer.")


def _load_payload(path: Path) -> tuple[list[dict[str, Any]], int, str | None]:
    raw = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=_reject_duplicate_keys,
        parse_float=Decimal,
        parse_int=Decimal,
        parse_constant=_reject_non_finite_constant,
    )
    if not isinstance(raw, dict):
        raise ValueError("Input JSON must be an object with required 'round' and 'reviews' fields.")

    unexpected = raw.keys() - {"pr", "round", "reviews"}
    if unexpected:
        raise ValueError(f"Unexpected report fields: {', '.join(sorted(unexpected))}.")

    round_num = _parse_round_value(raw.get("round"))
    pr_ref = _validate_pr_ref(raw.get("pr"))
    reviews = raw.get("reviews")

    if not isinstance(reviews, list) or not all(isinstance(r, dict) for r in reviews):
        raise ValueError("'reviews' must be a list of JSON objects.")

    return reviews, round_num, pr_ref


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _text_list(review: dict[str, Any], name: str, errors: list[str]) -> list[str]:
    values = review.get(name)
    if not isinstance(values, list) or not all(_text(value) for value in values):
        errors.append(f"'{name}' must be a list of non-empty strings")
        return []
    return [value.strip() for value in values]


def _check_blockers(findings: list[Any], errors: list[str]) -> None:
    for index, finding in enumerate(findings, 1):
        label = f"blocker {index}"
        if not isinstance(finding, dict):
            errors.append(f"{label} must be an object")
            continue
        if finding.get("severity") not in ("critical", "high", "medium"):
            errors.append(f"{label} must have critical, high or medium severity")
        for field in ("location", "issue", "expected", "evidence", "impact", "why_blocking", "suggested_fix"):
            if not _text(finding.get(field)):
                errors.append(f"{label} requires '{field}'")


def review_fields(review: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Validate the evidence contract for both live and historical reviews.

    Identity, commit binding, and the publication decision belong to the caller.
    """
    review_errors: list[str] = []
    verdict = review.get("verdict")
    if verdict not in ("approve", "changes_requested", "insufficient_evidence"):
        review_errors.append(f"invalid verdict {verdict!r}")

    confidence = review.get("confidence")
    if confidence not in ("high", "moderate", "insufficient"):
        review_errors.append("confidence must be high, moderate or insufficient")
    elif confidence == "insufficient" and verdict != "insufficient_evidence":
        review_errors.append("insufficient evidence for approval")
    coverage = _text_list(review, "coverage", review_errors)
    if not coverage:
        review_errors.append("describe what was checked in 'coverage'")
    risks = _text_list(review, "residual_risks", review_errors)
    if verdict == "insufficient_evidence" and not risks:
        review_errors.append("identify missing evidence in 'residual_risks'")

    readiness_dec, readiness_errs = _parse_readiness(review.get("readiness"))
    review_errors.extend(readiness_errs)

    if "blocking_findings" not in review or not isinstance(review["blocking_findings"], list):
        review_errors.append("'blocking_findings' must be a list")
        blocking_list: list[Any] = []
    else:
        _check_blockers(review["blocking_findings"], review_errors)
        blocking_list = _to_json_safe(review["blocking_findings"])
    if verdict == "changes_requested" and not blocking_list:
        review_errors.append("changes_requested requires an evidenced blocker")
    if verdict != "changes_requested" and blocking_list:
        review_errors.append("blocking findings require changes_requested")

    notes_list = _text_list(review, "non_blocking_notes", review_errors)

    summary = review.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        review_errors.append("'summary' must be a non-empty string")
        summary_clean = ""
    else:
        summary_clean = summary.strip()

    readiness_json: float | str | None
    if readiness_dec is None:
        readiness_json = None
    elif _is_one_decimal_place(readiness_dec):
        readiness_json = float(readiness_dec)
    else:
        readiness_json = _format_decimal_exact(readiness_dec)

    return {
        "verdict": _to_json_safe(verdict),
        "readiness": readiness_json,
        "confidence": _to_json_safe(confidence),
        "coverage": coverage,
        "residual_risks": risks,
        "readiness_display": _format_readiness_cell(readiness_dec),
        "blocking_findings": blocking_list,
        "non_blocking_notes": notes_list,
        "summary": summary_clean,
    }, review_errors


def evaluate_gate(
    reviews: list[dict[str, Any]],
    expected_head_sha: str,
    *,
    round_num: int,
    pr_ref: str | None = None,
) -> dict[str, Any]:
    """Require exactly one independent Astra approval for the live head."""
    if not _is_valid_sha40(expected_head_sha):
        raise ValueError(f"Expected a 40-character hex commit SHA for --head-sha, got: {expected_head_sha!r}")

    validated_round = _parse_round_value(round_num)
    target_sha = _normalize_sha(expected_head_sha)
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    evaluated: list[dict[str, Any]] = []

    limit = round_limit(pr_ref)
    if validated_round > limit:
        errors.append(
            f"Round {validated_round} exceeds the maximum allowed {limit} rounds; "
            "keep the PR as Draft and escalate to the user."
        )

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

        if key in seen:
            errors.append(f"Duplicate review entry for {provider}/{model}.")
            continue
        seen.add(key)

        label = "Astra" if key == ASTRA else "Unexpected reviewer"
        review_errors: list[str] = []

        if key != ASTRA:
            review_errors.append("only Astra may review")
        if "round" in review and (isinstance(review["round"], bool) or review["round"] != validated_round):
            review_errors.append(f"review round does not match report round {validated_round}")

        head_sha = review.get("head_sha")
        if not _is_valid_sha40(head_sha):
            review_errors.append(f"invalid or non-40-char head_sha {head_sha!r}")
        elif _normalize_sha(head_sha) != target_sha:
            review_errors.append(f"stale head_sha {_normalize_sha(head_sha)[:12]} != {target_sha[:12]}")

        fields, field_errors = review_fields(review)
        review_errors.extend(field_errors)
        if fields["verdict"] != "approve":
            review_errors.append(f"verdict is {fields['verdict']!r}")
        if fields["blocking_findings"]:
            review_errors.append(f"{len(fields['blocking_findings'])} blocking finding(s)")
        if not field_errors and fields["readiness"] < float(THRESHOLD):
            review_errors.append(f"readiness {fields['readiness']:.1f} < {THRESHOLD:.1f}")

        task_id = review.get("task_id")
        if task_id is not None and (not isinstance(task_id, str) or not task_id.strip()):
            review_errors.append("'task_id' must be a non-empty string when provided")
            task_id_clean: str | None = None
        else:
            task_id_clean = task_id.strip() if isinstance(task_id, str) else None

        if review_errors:
            errors.append(f"{label} ({provider}/{model}): " + "; ".join(review_errors))

        evaluated.append(
            {
                "label": label,
                "provider": provider,
                "model": model,
                "required": key == ASTRA,
                "head_sha": _normalize_sha(head_sha) if _is_valid_sha40(head_sha) else str(head_sha),
                **fields,
                "task_id": task_id_clean,
                "passed": len(review_errors) == 0,
            }
        )

    missing_seats = []
    if ASTRA not in seen:
        missing_seats.append(f"Astra ({ASTRA[0]}/{ASTRA[1]})")
        errors.append(f"Missing required reviewer: {missing_seats[0]}.")

    return {
        "passed": len(errors) == 0,
        "threshold": float(THRESHOLD),
        "max_rounds": limit,
        "round": validated_round,
        "head_sha": target_sha,
        "required_panel_size": 1,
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
    if round_num is not None and _parse_round_value(round_num) != result["round"]:
        raise ValueError("Cannot render a different review round.")
    validated_pr = _validate_pr_ref(pr_ref) if pr_ref is not None else None

    if result["max_rounds"] != round_limit(validated_pr):
        raise ValueError("Review round limit does not match the target PR.")

    lines: list[str] = [
        f"## Astra PR Review Gate: {status_text}",
        "",
        f"- **Commit SHA**: {_md_code_span(str(result['head_sha']))}",
        f"- **Readiness threshold**: `{result['threshold']:.1f} / 10.0` "
        "(zero blocking findings)",
        f"- **Round**: `{result['round']} / {result['max_rounds']}`",
    ]
    if validated_pr:
        lines.append(f"- **PR**: {_md_code_span(validated_pr)}")

    lines.extend(
        [
            "",
            "| Reviewer | Provider / Model | Readiness | Confidence | Verdict | Blocking Findings | Status |",
            "| --- | --- | ---: | --- | --- | ---: | --- |",
        ]
    )

    for r in result["reviews"]:
        score = _escape_md_inline(str(r.get("readiness_display", "invalid")))
        verdict_cell = _md_code_span(str(r["verdict"]), in_table=True)
        status_cell = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {_escape_md_inline(str(r['label']))} "
            f"| {_md_code_span(str(r['provider']), in_table=True)} / {_md_code_span(str(r['model']), in_table=True)} "
            f"| {score} | {_escape_md_inline(str(r['confidence']))} "
            f"| {verdict_cell} "
            f"| {len(r['blocking_findings'])} "
            f"| {status_cell} |"
        )

    for seat in result["missing_seats"]:
        lines.append(f"| {_escape_md_inline(str(seat))} | missing | — | — | `missing` | — | FAIL |")

    lines.append("")
    lines.append("### Reviewer Notes")
    lines.append("")
    for r in result["reviews"]:
        summary = _escape_md_inline(r["summary"]) if r["summary"] else "No summary provided."
        seat_id = f"{r['provider']}/{r['model']}"
        lines.append(
            f"- **{_escape_md_inline(str(r['label']))}** "
            f"({_md_code_span(seat_id)}) — {summary}"
        )
        for item in r["coverage"]:
            lines.append(f"  - Checked: {_escape_md_inline(item)}")
        for item in r["residual_risks"]:
            lines.append(f"  - Residual risk: {_escape_md_inline(item)}")
        for finding in r["blocking_findings"]:
            if isinstance(finding, dict):
                raw_loc = finding.get("location")
                loc_text = str(raw_loc).strip() if raw_loc is not None else ""
                loc = _md_code_span(loc_text or "unknown")
                sev = _escape_md_inline(str(finding.get("severity", "unspecified")))
                issue = _escape_md_inline(str(finding.get("issue", "")))
                detail = f"\\[{sev}\\] {loc}: {issue}"
                lines.append(f"  - Blocking: {detail}")
                for key in ("expected", "evidence", "impact", "why_blocking", "suggested_fix"):
                    if finding.get(key):
                        title = key.replace("_", " ").capitalize()
                        lines.append(f"    - {title}: {_escape_md_inline(str(finding[key]))}")
            else:
                lines.append(f"  - Blocking: {_escape_md_inline(str(finding))}")
        for note in r["non_blocking_notes"]:
            lines.append(f"  - Note: {_escape_md_inline(str(note))}")

    if result["errors"]:
        lines.append("")
        lines.append("### Gate Failures")
        lines.append("")
        for err in result["errors"]:
            lines.append(f"- {_escape_md_inline(str(err))}")

    return "\n".join(lines) + "\n"


def require_public_approval(body: str, pr_url: str, head: str) -> None:
    """Check the owner's published decision, with no private reviewer metadata."""
    # Keep the public format strict. A quoted table, a second vote or a failure
    # appended to the report must not authorize a merge.
    provider, model = map(re.escape, ASTRA)
    limit = round_limit(pr_url)
    match = re.fullmatch(
        r"## Astra PR Review Gate: PASSED\n\n"
        rf"- \*\*Commit SHA\*\*: `{re.escape(head)}`\n"
        rf"- \*\*Readiness threshold\*\*: `{re.escape(str(THRESHOLD))} / 10\.0` \(zero blocking findings\)\n"
        rf"- \*\*Round\*\*: `([1-9]) / {limit}`\n"
        rf"- \*\*PR\*\*: `{re.escape(pr_url)}`\n\n"
        r"\| Reviewer \| Provider / Model \| Readiness \| Confidence \| Verdict \| Blocking Findings \| Status \|\n"
        r"\| --- \| --- \| ---: \| --- \| --- \| ---: \| --- \|\n"
        rf"\| Astra \| `{provider}` / `{model}` \| ([0-9]{{1,2}}\.[0-9]) / 10 \| (?:high|moderate) "
        r"\| `approve` \| 0 \| PASS \|\n\n### Reviewer Notes\n\n"
        rf"- \*\*Astra\*\* \(`{provider}/{model}`\) — \S[^\n]*"
        r"(?:\n  - Checked: \S[^\n]*)+"
        r"(?:\n  - (?:Residual risk|Note): \S[^\n]*)*",
        body,
    )
    if not match or int(match[1]) > limit or not THRESHOLD <= Decimal(match[2]) <= MAX_READINESS:
        raise ValueError("Expected a passing Astra report for this PR and head")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Visceral's independent Astra PR review."
    )
    parser.add_argument(
        "--head-sha",
        required=True,
        help="Exact 40-character git commit SHA currently pushed to the PR branch.",
    )
    parser.add_argument(
        "--pr",
        help="Require the report's 'pr' field to match this exact PR URL or '#number'.",
    )
    parser.add_argument(
        "--round",
        type=int,
        help="Require the report to match the current review round.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to JSON file containing the Astra review.",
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
        if args.pr is not None and pr_ref != _validate_pr_ref(args.pr):
            raise ValueError("Review report is missing 'pr' or does not match --pr.")
        if args.round is not None and round_num != args.round:
            raise ValueError("Review report does not match --round.")
        result = evaluate_gate(reviews, args.head_sha, round_num=round_num, pr_ref=pr_ref)
        markdown = render_markdown(result, pr_ref=pr_ref)
        if args.markdown_out is not None:
            args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
            args.markdown_out.write_text(markdown, encoding="utf-8")
    except (OSError, ValueError, InvalidOperation, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(markdown, end="")

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
