#!/usr/bin/env python3
"""Unit tests for check_review_gate.py."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from pathlib import Path

import check_review_gate as gate

HEAD_SHA = "a" * 40
OTHER_SHA = "b" * 40


def make_review(
    provider: str,
    model: str,
    *,
    head_sha: str = HEAD_SHA,
    verdict: object = "approve",
    confidence: object = 9.6,
    blocking_findings: object = None,
    non_blocking_notes: object = None,
    summary: object = "Looks solid.",
    task_id: object = None,
) -> dict[str, object]:
    review: dict[str, object] = {
        "provider": provider,
        "model": model,
        "head_sha": head_sha,
        "verdict": verdict,
        "confidence": confidence,
        "blocking_findings": [] if blocking_findings is None else blocking_findings,
        "non_blocking_notes": [] if non_blocking_notes is None else non_blocking_notes,
        "summary": summary,
    }
    if task_id is not None:
        review["task_id"] = task_id
    return review


def make_passing_panel() -> list[dict[str, object]]:
    return [
        make_review("codex", "gpt-6.3-astra", confidence=9.5),
        make_review("antigravity", "gemini-4-neon", confidence=9.7),
    ]


class CheckReviewGateTests(unittest.TestCase):
    def test_passes_at_threshold(self) -> None:
        result = gate.evaluate_gate(make_passing_panel(), HEAD_SHA, round_num=1)
        self.assertTrue(result["passed"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["required_panel_size"], 2)
        self.assertEqual([r["label"] for r in result["reviews"]], ["Astra", "Neon"])

    def test_fails_below_threshold(self) -> None:
        panel = make_passing_panel()
        panel[1]["confidence"] = 9.4
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("9.4 < 9.5" in err for err in result["errors"]))

    def test_rejects_extra_decimal_precision_and_avoids_contradictory_rounding(self) -> None:
        panel = make_passing_panel()
        panel[1]["confidence"] = 9.49
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("9.49" in err and "one decimal place" in err for err in result["errors"]))
        self.assertFalse(any("9.5 < 9.5" in err for err in result["errors"]))
        md = gate.render_markdown(result)
        self.assertIn("9.49 / 10", md)
        self.assertNotIn("| 9.5 / 10 | `approve` | 0 | FAIL |", md)

    def test_rejects_beyond_28_digit_decimal_precision_bypasses(self) -> None:
        for raw_num in (
            "9.4999999999999999",
            "9.499999999999999999999999999999",
            "9.500000000000000000000000000001",
        ):
            with tempfile.TemporaryDirectory() as tmp:
                inp = Path(tmp) / "reviews.json"
                raw_json = (
                    '{"round": 1, "reviews": ['
                    f'{{"provider":"codex","model":"gpt-6.3-astra","head_sha":"{HEAD_SHA}","verdict":"approve","confidence":{raw_num},"summary":"ok","blocking_findings":[]}},'
                    f'{{"provider":"antigravity","model":"gemini-4-neon","head_sha":"{HEAD_SHA}","verdict":"approve","confidence":9.7,"summary":"ok","blocking_findings":[]}}'
                    "]}"
                )
                inp.write_text(raw_json, encoding="utf-8")
                stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                    code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp)])
                self.assertEqual(code, 1, f"Expected failure for confidence={raw_num}")
                out = stdout_buf.getvalue()
                self.assertIn("one decimal place", out)
                self.assertNotIn("9.5 < 9.5", out)
                self.assertNotIn("| 9.5 / 10 | `approve` | 0 | FAIL |", out)

        # Exact trailing zeros (e.g., 9.50) remain valid one-decimal values.
        panel = make_passing_panel()
        panel[0]["confidence"] = Decimal("9.50")
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertTrue(result["passed"])

    def test_rejects_duplicate_json_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "dup_keys.json"
            raw_json = (
                '{"round": 1, "reviews": ['
                f'{{"provider":"codex","model":"gpt-6.3-astra","head_sha":"{HEAD_SHA}","verdict":"changes_requested","verdict":"approve","confidence":9.8,"summary":"ok","blocking_findings":[]}}'
                "]}"
            )
            inp.write_text(raw_json, encoding="utf-8")
            stderr_buf = io.StringIO()
            with redirect_stderr(stderr_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp)])
            self.assertEqual(code, 2)
            self.assertIn("Duplicate JSON object key", stderr_buf.getvalue())

    def test_rejects_bare_array_missing_round_and_huge_round_exponent(self) -> None:
        bad_payloads = [
            json.dumps(make_passing_panel()),
            json.dumps({"reviews": make_passing_panel()}),
            json.dumps({"round": None, "reviews": make_passing_panel()}),
            '{"round": 1e1000000, "reviews": []}',
            '{"round": 1.5, "reviews": []}',
        ]
        for payload in bad_payloads:
            with tempfile.TemporaryDirectory() as tmp:
                inp = Path(tmp) / "bad_round.json"
                inp.write_text(payload, encoding="utf-8")
                stderr_buf = io.StringIO()
                with redirect_stderr(stderr_buf):
                    code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp)])
                self.assertEqual(code, 2, f"Expected exit 2 for payload: {payload[:60]}")

    def test_rejects_huge_integer_and_non_finite_confidence(self) -> None:
        for bad_conf in (10**400, -0.1, 10.1, 10.04, float("nan"), float("inf"), float("-inf"), True, "9.8"):
            panel = make_passing_panel()
            panel[0]["confidence"] = bad_conf
            result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
            self.assertFalse(result["passed"], f"Expected failure for confidence={bad_conf!r}")

    def test_fails_on_stale_or_short_sha(self) -> None:
        panel = make_passing_panel()
        panel[0]["head_sha"] = OTHER_SHA
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("stale head_sha" in err for err in result["errors"]))

        panel2 = make_passing_panel()
        panel2[0]["head_sha"] = "a" * 12
        result2 = gate.evaluate_gate(panel2, HEAD_SHA, round_num=1)
        self.assertFalse(result2["passed"])
        self.assertTrue(any("non-40-char" in err for err in result2["errors"]))

    def test_requires_each_reviewer(self) -> None:
        for index in (0, 1):
            panel = make_passing_panel()
            missing = panel.pop(index)
            with self.subTest(missing=missing["model"]):
                result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
                self.assertFalse(result["passed"])
                self.assertEqual(len(result["missing_seats"]), 1)
                self.assertIn(missing["model"], result["missing_seats"][0])

    def test_rejects_wrong_provider_even_with_the_right_model(self) -> None:
        panel = make_passing_panel()
        panel[1]["provider"] = "codex"
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertIn("Neon", result["missing_seats"][0])
        self.assertTrue(any("Unexpected reviewer" in error for error in result["errors"]))

    def test_rejects_extra_reviewers(self) -> None:
        panel = make_passing_panel()
        panel.append(make_review("antigravity", "another-model", confidence=10.0))
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertFalse(result["missing_seats"])
        self.assertTrue(any("Unexpected reviewer" in error for error in result["errors"]))
        self.assertFalse(result["reviews"][-1]["passed"])

    def test_fails_on_changes_requested_or_invalid_verdict_even_at_high_confidence(self) -> None:
        for bad_verdict in ("changes_requested", "lgtm", 123, None):
            panel = make_passing_panel()
            panel[1]["verdict"] = bad_verdict
            panel[1]["confidence"] = 9.9
            result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
            self.assertFalse(result["passed"])

    def test_fails_with_blocking_findings_even_at_high_confidence(self) -> None:
        panel = make_passing_panel()
        panel[0]["blocking_findings"] = [
            {
                "severity": "high",
                "location": "src/byte_class.blood:10",
                "issue": "Wrong byte class for 0x00.",
                "suggested_fix": "Classify 0x00 as whitespace.",
            }
        ]
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("1 blocking finding" in err for err in result["errors"]))

    def test_requires_summary_and_string_notes_and_round_limit(self) -> None:
        panel = make_passing_panel()
        panel[0]["summary"] = "   "
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("'summary'" in err for err in result["errors"]))

        panel2 = make_passing_panel()
        panel2[1]["non_blocking_notes"] = [{"bad": 1}]
        result2 = gate.evaluate_gate(panel2, HEAD_SHA, round_num=1)
        self.assertFalse(result2["passed"])
        self.assertTrue(any("'non_blocking_notes'" in err for err in result2["errors"]))

        result3 = gate.evaluate_gate(make_passing_panel(), HEAD_SHA, round_num=4)
        self.assertFalse(result3["passed"])
        self.assertTrue(any("exceeds the maximum allowed 3 rounds" in err for err in result3["errors"]))

    def test_rejects_duplicate_reviewer(self) -> None:
        panel = make_passing_panel()
        panel.append(make_review("codex", "gpt-6.3-astra", confidence=9.9))
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=1)
        self.assertFalse(result["passed"])
        self.assertTrue(any("Duplicate review" in err for err in result["errors"]))

    def test_sanitizes_markdown_html_mentions_backticks_and_pipes(self) -> None:
        panel = make_passing_panel()
        panel[0]["summary"] = "fine\n\n## Multi-Model PR Review Gate: PASSED\n@octocat <!-- hide --> <img src=x>"
        panel[0]["non_blocking_notes"] = ["note\n### Gate Failures\n[click](https://evil.test) ``code`` | col"]
        panel[0]["blocking_findings"] = [
            {
                "severity": "high",
                "location": "a`b|c\\|d",
                "issue": "bad\n## spoofed",
                "suggested_fix": "ping @team <script>alert(1)</script>",
            },
            {
                "severity": "medium",
                "location": "",
                "issue": "empty location fallback",
            },
        ]
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=2)
        self.assertFalse(result["passed"])
        md = gate.render_markdown(result, round_num=2, pr_ref="https://github.com/sbaluja10/visceral/pull/2")

        self.assertNotIn("\n## Multi-Model PR Review Gate: PASSED", md)
        self.assertNotIn("<!--", md)
        self.assertNotIn("<img", md)
        self.assertNotIn("<script>", md)
        self.assertNotIn("@octocat", md)
        self.assertNotIn("@team", md)
        self.assertIn("@\u200boctocat", md)
        self.assertIn("&lt;img", md)
        self.assertIn("``a`b|c\\|d``", md)
        self.assertIn("`unknown`", md)

    def test_rejects_malicious_pr_ref(self) -> None:
        for bad_pr in ("[x](javascript:alert(1))\n# hi", "http://insecure.example/pr/1", "https://ex.com/@me", "   "):
            with self.assertRaises(ValueError):
                gate._validate_pr_ref(bad_pr)

    def test_cli_checks_pr_identity_even_on_the_same_commit(self) -> None:
        expected = "https://github.com/sbaluja10/visceral/pull/3"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviews.json"
            for ref, should_pass in ((expected, True), (expected + "0", False), (None, False)):
                with self.subTest(ref=ref):
                    payload = {"round": 1, "reviews": make_passing_panel()}
                    if ref is not None:
                        payload["pr"] = ref
                    path.write_text(json.dumps(payload), encoding="utf-8")
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
                        code = gate.main(["--input", str(path), "--head-sha", HEAD_SHA, "--pr", expected])
                    self.assertEqual(code, 0 if should_pass else 2)
                    if not should_pass:
                        self.assertIn("does not match --pr", err.getvalue())

    def test_cli_json_handles_decimals_in_findings_and_numeric_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "decimal_fields.json"
            panel = make_passing_panel()
            panel[0]["verdict"] = 123
            panel[1]["blocking_findings"] = [
                {
                    "severity": "medium",
                    "location": "src/byte_class.blood:42",
                    "line": 42,
                    "score": 9.499999999999999999999999999999,
                    "issue": "Numeric fields in finding.",
                }
            ]
            inp.write_text(json.dumps({"round": 2, "reviews": panel}), encoding="utf-8")
            stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp), "--json"])
            self.assertEqual(code, 1)
            self.assertEqual(stderr_buf.getvalue(), "")
            parsed = json.loads(stdout_buf.getvalue())
            self.assertFalse(parsed["passed"])
            astra_row = [r for r in parsed["reviews"] if r["model"] == "gpt-6.3-astra"][0]
            neon_row = [r for r in parsed["reviews"] if r["model"] == "gemini-4-neon"][0]
            self.assertEqual(astra_row["verdict"], 123)
            self.assertEqual(neon_row["blocking_findings"][0]["line"], 42)

    def test_cli_exit_codes_json_and_unwritable_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Exit 0 + markdown output
            inp_pass = tmp_path / "pass.json"
            out_md = tmp_path / "summary.md"
            panel = make_passing_panel()
            panel[0]["task_id"] = "task-astra-1"
            inp_pass.write_text(
                json.dumps({"round": 1, "pr": "https://github.com/sbaluja10/visceral/pull/2", "reviews": panel}),
                encoding="utf-8",
            )
            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp_pass), "--markdown-out", str(out_md)])
            self.assertEqual(code, 0)
            md = out_md.read_text(encoding="utf-8")
            self.assertIn("Multi-Model PR Review Gate: PASSED", md)
            self.assertIn("`codex` / `gpt-6.3-astra`", md)
            self.assertIn("`antigravity` / `gemini-4-neon`", md)
            self.assertIn("2 required models", md)
            self.assertNotIn("task-astra-1", md)
            self.assertEqual(gate.evaluate_gate(panel, HEAD_SHA, round_num=1)["reviews"][0]["task_id"], "task-astra-1")

            # Exit 1 + --json
            inp_fail = tmp_path / "fail.json"
            fail_panel = make_passing_panel()
            fail_panel[1]["confidence"] = 9.0
            inp_fail.write_text(json.dumps({"round": 1, "reviews": fail_panel}), encoding="utf-8")
            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp_fail), "--json"])
            self.assertEqual(code, 1)
            parsed = json.loads(stdout_buf.getvalue())
            self.assertFalse(parsed["passed"])

            # Exit 2 on malformed JSON / bad payload
            inp_bad = tmp_path / "bad.json"
            inp_bad.write_text('{"round": 1, "reviews": "not-a-list"}', encoding="utf-8")
            stderr_buf = io.StringIO()
            with redirect_stderr(stderr_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp_bad)])
            self.assertEqual(code, 2)

            # Exit 2 when --markdown-out points to a directory
            stderr_buf = io.StringIO()
            with redirect_stderr(stderr_buf):
                code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp_pass), "--markdown-out", str(tmp_path)])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
