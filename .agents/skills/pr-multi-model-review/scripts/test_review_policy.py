"""The same evidence and independence rules apply to both panels."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_review_gate as gate
from test_check_review_gate import HEAD_SHA, OTHER_SHA, make_passing_panel, make_review


def failure():
    return {
        "provider": "antigravity", "model": "gemini-4-neon", "status": "failed",
        "reason": "quota_exhausted", "round": 1, "head_sha": HEAD_SHA,
        "task_id": "private-task-id",
    }


def fallback():
    return [make_review(*gate.ASTRA), make_review(*gate.SOL)]


def evaluate(panel, record=None):
    return gate.evaluate_gate(panel, HEAD_SHA, round_num=1, neon_failure=record)


class ReviewPolicyTests(unittest.TestCase):
    def test_quota_only_and_same_head_and_round(self):
        self.assertFalse(evaluate(fallback())["passed"])
        for change in (
            {"provider": "codex"}, {"model": "any"}, {"status": "completed"},
            {"reason": "timeout"}, {"reason": "unavailable"}, {"reason": "changes_requested"},
            {"round": True}, {"round": 2}, {"head_sha": OTHER_SHA}, {"task_id": " "},
            {"verdict": "changes_requested"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(fallback(), failure() | change)

    def test_no_substitution_of_a_returned_review_or_third_vote(self):
        for panel in (make_passing_panel(), make_passing_panel() + [make_review(*gate.SOL)],
                      fallback()[1:], [make_review(*gate.SOL)] * 2):
            self.assertFalse(evaluate(panel, failure())["passed"])

    def test_both_must_pass_even_on_fallback(self):
        for seat in (0, 1):
            for field, value in (("head_sha", OTHER_SHA), ("readiness", 9.4),
                                 ("confidence", "insufficient"), ("verdict", "changes_requested")):
                panel = fallback()
                panel[seat][field] = value
                self.assertFalse(evaluate(panel, failure())["passed"])

    def test_quota_disclosure_omits_task_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "round.json"
            report.write_text(json.dumps({"round": 1, "reviews": fallback(), "neon_failure": failure()}))
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(gate.main(["--head-sha", HEAD_SHA, "--input", str(report)]), 0)
            self.assertIn("gpt-6.2-sol", out.getvalue())
            self.assertIn("quota", out.getvalue())
            self.assertNotIn("private-task-id", out.getvalue())

    def test_rejects_replay_of_an_earlier_round(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "round.json"
            report.write_text(json.dumps({"round": 1, "reviews": fallback(), "neon_failure": failure()}))
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(gate.main(["--head-sha", HEAD_SHA, "--input", str(report), "--round", "2"]), 2)
            self.assertIn("does not match --round", err.getvalue())

    def test_legacy_numeric_confidence_is_never_readiness(self):
        panel = make_passing_panel()
        panel[0]["confidence"] = panel[0].pop("readiness")
        self.assertFalse(evaluate(panel)["passed"])

    def test_coverage_and_confidence_are_independent_of_readiness(self):
        panel = make_passing_panel()
        panel[0].update(confidence="moderate", residual_risks=["@team <img>"])
        result = evaluate(panel)
        self.assertTrue(result["passed"])
        md = gate.render_markdown(result)
        self.assertIn("9.5 / 10 | moderate", md)
        self.assertIn("Traced the byte classifier", md)
        self.assertIn("Residual risk", md)
        self.assertNotIn("@team", md)
        self.assertNotIn("<img>", md)
        for field, value in (("coverage", []), ("coverage", [" "]), ("coverage", "ok"),
                             ("confidence", 10), ("confidence", "insufficient"),
                             ("verdict", "insufficient_evidence"), ("residual_risks", None),
                             ("residual_risks", [True])):
            with self.subTest(field=field, value=value):
                self.assertFalse(evaluate([panel[0] | {field: value}, panel[1]])["passed"])

    def test_blockers_need_a_demonstrated_consequence(self):
        finding = {
            "severity": "medium", "location": "src/reader.blood:12",
            "issue": "Indirect null is rejected.", "expected": "Null means absent.",
            "evidence": "Replace /F null with /F 5 0 R resolving to null.",
            "impact": "A valid page fails.", "why_blocking": "Breaks a supported layout.",
            "suggested_fix": "Resolve the reference before classification.",
        }
        panel = make_passing_panel()
        panel[0].update(verdict="changes_requested", readiness=8.0, blocking_findings=[finding])
        result = evaluate(panel)
        self.assertFalse(result["passed"])
        self.assertIn("Breaks a supported layout", gate.render_markdown(result))
        for field in finding:
            panel[0]["blocking_findings"] = [finding | {field: " "}]
            errors = " ".join(evaluate(panel)["errors"])
            self.assertIn(field, errors)
        for severity in ("advisory", "low", "unknown"):
            panel[0]["blocking_findings"] = [finding | {"severity": severity}]
            self.assertIn("critical, high or medium", " ".join(evaluate(panel)["errors"]))
        panel[0]["blocking_findings"] = []
        self.assertIn("requires an evidenced blocker", " ".join(evaluate(panel)["errors"]))
