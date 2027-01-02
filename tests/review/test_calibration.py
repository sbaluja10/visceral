"""Offline policy and scoring checks. Historical export also runs in full clones."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.review import calibration as cal


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_manifest_and_reviewer_brief(self):
        cases = cal.load_cases()
        self.assertEqual(len({row["head"] for row in cases}), 30)
        self.assertNotIn("9.5", cal.BRIEF.read_text())
        for row in cases:
            self.assertEqual(row["kind"] == "clean", row["fix"] is None)

    def test_export(self):
        if not (cal.ROOT / ".git").exists() or cal.git("rev-parse", "--is-shallow-repository").strip() == b"true":
            self.skipTest("Historical packet export needs a full Git clone")
        cases = cal.load_cases()
        packets = self.root / "blind"
        cal.prepare(cases, packets)
        for case in cases:
            packet = packets / case["id"]
            self.assertEqual({p.name for p in packet.iterdir()}, {"after", "change.diff", "review.md"})
            self.assertGreater((packet / "change.diff").stat().st_size, 0)
            for path in packet.rglob("*"):
                if path.is_file():
                    data = path.read_bytes()
                    self.assertNotIn(case["expected"].encode(), data)
                    if case["fix"]:
                        self.assertNotIn(case["fix"].encode(), data)
        with self.assertRaises(FileExistsError):
            cal.prepare(cases, packets)

    def write(self, name, value):
        (self.root / f"{name}.json").write_text(json.dumps(value))

    @staticmethod
    def response(name, verdict="approve", severities=()):
        blocker = {"location": "reader:1", "issue": "Incorrect range", "expected": "Closed range",
                   "evidence": "Checked endpoints", "impact": "Lost last item",
                   "why_blocking": "Incorrect result", "suggested_fix": "Include last item"}
        abstain = verdict == "insufficient_evidence"
        return {"head_sha": name, "provider": "test", "model": "fixture", "verdict": verdict,
                "readiness": 8.0 if verdict != "approve" else 9.8,
                "confidence": "insufficient" if abstain else "high", "summary": "Reviewed ranges",
                "coverage": ["Inspected the loop"], "residual_risks": ["Missing inputs"] if abstain else [],
                "blocking_findings": [dict(blocker, severity=s) for s in severities], "non_blocking_notes": []}

    def test_invalid_responses_cannot_earn_credit(self):
        cases = [{"id": "a", "kind": "clean", "severity": "none"}]
        self.write("adjudications", {"a": {"confirmed": [], "match": None, "reason": "Clean control"}})
        for change in ({"confidence": "insufficient"}, {"coverage": []}, {"coverage": [" "]},
                       {"confidence": "insufficient", "coverage": []}, {"readiness": 9.51},
                       {"verdict": "changes_requested", "blocking_findings": [{"severity": "high"}]},
                       {"verdict": "insufficient_evidence", "residual_risks": []}):
            self.write("a", self.response("a") | change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "invalid response"):
                cal.score(cases, self.root)

    def test_metrics_count_findings_and_cases_separately(self):
        cases = [
            {"id": "a", "kind": "defect", "severity": "high"},
            {"id": "b", "kind": "gap", "severity": "medium"},
            {"id": "c", "kind": "clean", "severity": "none"},
            {"id": "d", "kind": "minor", "severity": "low"},
        ]
        labels = {}
        for name, verdict, severities in (
            ("a", "changes_requested", ["medium", "high"]),
            ("b", "approve", []),
            ("c", "changes_requested", ["medium"]),
            ("d", "insufficient_evidence", []),
        ):
            self.write(name, self.response(name, verdict, severities))
            labels[name] = {"match": None, "confirmed": [], "reason": "Fixture"}
        labels["a"].update(match=1, confirmed=[1])
        self.write("adjudications", labels)
        summary = cal.score(cases, self.root)
        self.assertEqual(summary["confirmed_blockers"], cal.rate(1, 3))
        self.assertEqual(summary["detection"]["high"], cal.rate(1, 1))
        self.assertEqual(summary["detection"]["medium"], cal.rate(0, 1))
        self.assertIsNone(summary["detection"]["critical"]["percent"])
        self.assertEqual(summary["severity_agreement_on_matches"], cal.rate(0, 1))
        self.assertEqual(summary["blocked_clean"], cal.rate(1, 1))
        self.assertEqual(summary["blocked_minor"], cal.rate(0, 1))
        self.assertEqual(summary["insufficient_evidence"], cal.rate(1, 4))

        for patch in ({"confirmed": [1, 1]}, {"confirmed": [3]}, {"match": 2}, {"match": True}):
            self.write("adjudications", labels | {"a": labels["a"] | patch})
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                cal.score(cases, self.root)
        del labels["b"]
        self.write("adjudications", labels)
        with self.assertRaisesRegex(ValueError, "every case"):
            cal.score(cases, self.root)

    def test_outcomes(self):
        pr = {"pr": 1, "merged_sha": "a" * 40, "observed_through": "2026-12-01",
              "rounds": 1, "avoidable_rounds": [], "escaped_defects": []}
        other = pr | {"pr": 2, "rounds": 3, "avoidable_rounds": ["2, cosmetic only"],
                      "escaped_defects": ["fix A", "fix B"]}
        summary = cal.outcomes([pr, other])
        self.assertEqual(summary["prs_with_escapes"], cal.rate(1, 2))
        self.assertEqual(summary["escaped_defects"], 2)
        self.assertEqual(summary["avoidable_extra_rounds"], cal.rate(1, 2))
        for rounds in range(5, 10):
            summary = cal.outcomes([pr | {"pr": 97, "rounds": rounds}])
            self.assertEqual(summary["extra_rounds"], rounds - 1)
        self.assertEqual(cal.outcomes([pr | {"pr": 108, "rounds": 4}])["extra_rounds"], 3)
        self.assertEqual(cal.outcomes([pr | {"pr": 113, "rounds": 9}])["extra_rounds"], 8)
        for invalid in ([pr | {"pr": 113, "rounds": 10}], [pr | {"pr": 97, "rounds": 10}], [pr | {"pr": 108, "rounds": 5}],
                        [pr | {"rounds": 4}], [pr, pr], [other | {"rounds": 1}], [pr | {"escaped_defects": [""]}]):
            with self.assertRaises(ValueError):
                cal.outcomes(invalid)
