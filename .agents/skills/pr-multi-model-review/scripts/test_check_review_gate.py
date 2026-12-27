#!/usr/bin/env python3
"""Unit tests for check_review_gate.py."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import check_review_gate as gate

HEAD_SHA = "a" * 40
OTHER_SHA = "b" * 40


def make_review(
    provider: str,
    model: str,
    *,
    head_sha: str = HEAD_SHA,
    verdict: str = "approve",
    confidence: object = 9.6,
    blocking_findings: object = None,
    non_blocking_notes: object = None,
    summary: str = "Looks solid.",
) -> dict[str, object]:
    return {
        "provider": provider,
        "model": model,
        "head_sha": head_sha,
        "verdict": verdict,
        "confidence": confidence,
        "blocking_findings": [] if blocking_findings is None else blocking_findings,
        "non_blocking_notes": [] if non_blocking_notes is None else non_blocking_notes,
        "summary": summary,
    }


def make_passing_panel() -> list[dict[str, object]]:
    return [
        make_review("codex", "gpt-6.3-astra", confidence=9.5),
        make_review("antigravity", "gemini-4-neon", confidence=9.7),
        make_review("antigravity", "claude-opus-5-5", confidence=9.8),
    ]


class CheckReviewGateTests(unittest.TestCase):
    def test_passes_at_threshold(self) -> None:
        result = gate.evaluate_gate(make_passing_panel(), HEAD_SHA)
        self.assertTrue(result["passed"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["reviews"]), 3)

    def test_fails_below_threshold(self) -> None:
        panel = make_passing_panel()
        panel[1]["confidence"] = 9.4
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("9.4 < 9.5" in err for err in result["errors"]))

    def test_fails_on_stale_sha(self) -> None:
        panel = make_passing_panel()
        panel[0]["head_sha"] = OTHER_SHA
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("stale head_sha" in err for err in result["errors"]))

    def test_fails_when_missing_required_model(self) -> None:
        panel = make_passing_panel()[:2]
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["missing_seats"]), 1)
        self.assertIn("claude-opus-5-5", result["missing_seats"][0])

    def test_rejects_claude_agent_provider(self) -> None:
        panel = make_passing_panel()
        panel[2]["provider"] = "claudeAgent"
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("claudeAgent" in err for err in result["errors"]))

    def test_fails_with_blocking_findings_even_at_high_confidence(self) -> None:
        panel = make_passing_panel()
        panel[2]["blocking_findings"] = [
            {
                "severity": "high",
                "location": "src/byte_class.blood:10",
                "issue": "Wrong byte class for 0x00.",
                "suggested_fix": "Classify 0x00 as whitespace.",
            }
        ]
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("1 blocking finding" in err for err in result["errors"]))

    def test_rejects_boolean_confidence(self) -> None:
        panel = make_passing_panel()
        panel[0]["confidence"] = True
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("invalid confidence" in err for err in result["errors"]))

    def test_rejects_duplicate_reviewer(self) -> None:
        panel = make_passing_panel()
        panel.append(make_review("codex", "gpt-6.3-astra", confidence=9.9))
        result = gate.evaluate_gate(panel, HEAD_SHA)
        self.assertFalse(result["passed"])
        self.assertTrue(any("Duplicate review" in err for err in result["errors"]))

    def test_cli_exit_codes_and_markdown_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            inp = tmp_path / "reviews.json"
            out = tmp_path / "summary.md"
            inp.write_text(
                json.dumps({"round": 1, "pr": "https://example.com/pr/2", "reviews": make_passing_panel()}),
                encoding="utf-8",
            )
            code = gate.main(["--head-sha", HEAD_SHA, "--input", str(inp), "--markdown-out", str(out)])
            self.assertEqual(code, 0)
            md = out.read_text(encoding="utf-8")
            self.assertIn("Multi-Model PR Review Gate: PASSED", md)
            self.assertIn("`antigravity` / `claude-opus-5-5`", md)
            self.assertIn("9.5 / 10", md)


if __name__ == "__main__":
    unittest.main()
