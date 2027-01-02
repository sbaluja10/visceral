"""A live approval must come from Astra for this PR, head and round."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_review_gate as gate
from test_check_review_gate import HEAD_SHA, OTHER_SHA, make_passing_panel, make_review

PR = "https://github.com/sbaluja10/visceral/pull/3"


def evaluate(panel):
    return gate.evaluate_gate(panel, HEAD_SHA, round_num=1)


def validate_report(payload, *, head=HEAD_SHA, current_round=1):
    with tempfile.TemporaryDirectory() as directory:
        report = Path(directory) / "round.json"
        report.write_text(json.dumps(payload), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = gate.main(["--input", str(report), "--pr", PR, "--head-sha", head,
                              "--round", str(current_round), "--json"])
        return code, json.loads(out.getvalue()) if out.getvalue() else None, err.getvalue()


class ReviewPolicyTests(unittest.TestCase):
    def test_rejects_other_models_alone_or_alongside_astra(self):
        for provider, model in (("antigravity", "gemini-4-neon"), ("codex", "gpt-6.2-sol")):
            other = make_review(provider, model, readiness=10.0)
            for panel in ([other], [other, *make_passing_panel()], [*make_passing_panel(), other]):
                with self.subTest(models=[review["model"] for review in panel]):
                    result = evaluate(panel)
                    self.assertFalse(result["passed"])
                    self.assertTrue(any("Unexpected reviewer" in error for error in result["errors"]))

    def test_rejects_obsolete_quota_record(self):
        for record in (None, {"reason": "quota_exhausted"}):
            payload = {"pr": PR, "round": 1, "reviews": make_passing_panel(), "neon_failure": record}
            code, result, err = validate_report(payload)
            self.assertEqual(code, 2)
            self.assertIsNone(result)
            self.assertIn("neon_failure", err)

    def test_same_approval_can_be_rechecked_only_for_its_head_and_round(self):
        panel = make_passing_panel()
        panel[0]["round"] = 3
        payload = {"pr": PR, "round": 3, "reviews": panel}
        for _ in range(2):
            code, result, err = validate_report(payload, current_round=3)
            self.assertEqual(code, 0, err)
            self.assertTrue(result["passed"])
            self.assertEqual(result["head_sha"], HEAD_SHA)
            self.assertEqual(result["round"], 3)
        code, result, _ = validate_report(payload, head=OTHER_SHA, current_round=3)
        self.assertEqual(code, 1)
        self.assertFalse(result["passed"])
        self.assertIn("stale head_sha", " ".join(result["errors"]))

    def test_rejects_replay_of_an_earlier_round(self):
        payload = {"pr": PR, "round": 1, "reviews": make_passing_panel()}
        code, result, err = validate_report(payload, current_round=2)
        self.assertEqual(code, 2)
        self.assertIsNone(result)
        self.assertIn("does not match --round", err)

    def test_markdown_cannot_relabel_a_validated_round(self):
        result = evaluate(make_passing_panel())
        self.assertIn("**Round**: `1 / 3`", gate.render_markdown(result))
        with self.assertRaisesRegex(ValueError, "different review round"):
            gate.render_markdown(result, round_num=2)

    def test_rejects_conflicting_review_round(self):
        for value in (True, None, 2, "1"):
            with self.subTest(value=value):
                panel = make_passing_panel()
                panel[0]["round"] = value
                self.assertFalse(evaluate(panel)["passed"])

    def test_rejects_insufficient_evidence_even_with_a_high_score(self):
        panel = make_passing_panel()
        panel[0].update(verdict="insufficient_evidence", confidence="insufficient",
                        readiness=10.0, residual_risks=["Missing regression results."])
        result = evaluate(panel)
        self.assertFalse(result["passed"])
        self.assertIn("verdict is 'insufficient_evidence'", " ".join(result["errors"]))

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
                self.assertFalse(evaluate([panel[0] | {field: value}])["passed"])

    def test_blockers_need_a_demonstrated_consequence(self):
        finding = {
            "severity": "medium", "location": "src/reader.blood:12",
            "issue": "Indirect null is rejected.", "expected": "Null means absent.",
            "evidence": "Replace /F null with /F 5 0 R resolving to null.",
            "impact": "A valid page fails.", "why_blocking": "Breaks a supported layout.",
            "suggested_fix": "Resolve the reference before classification.",
        }
        panel = make_passing_panel()
        panel[0].update(verdict="changes_requested", readiness=10.0, blocking_findings=[finding])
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

    def test_require_complete_public_approval(self):
        panel = make_passing_panel()
        panel[0].update(readiness=10, confidence="moderate", non_blocking_notes=["A note."],
                        residual_risks=["Hosted tests only."], task_id="private")
        result = gate.evaluate_gate(panel, HEAD_SHA, round_num=3)
        body = gate.render_markdown(result, pr_ref=PR).rstrip()
        self.assertNotIn("private", body)
        gate.require_public_approval(body, PR, HEAD_SHA)
        for old, new in [("PASSED", "FAILED"), ("10.0 / 10 |", "9.4 / 10 |"), ("10.0 / 10 |", "10.1 / 10 |"),
                         ("3 / 3", "4 / 3"), ("moderate", "insufficient"),
                         ("approve", "changes_requested"), ("| 0 |", "| 1 |"), ("Checked:", "Note:"),
                         ("gpt-6.3-astra", "other"), (HEAD_SHA, OTHER_SHA), (PR, PR + "0")]:
            with self.subTest(field=old), self.assertRaises(ValueError):
                gate.require_public_approval(body.replace(old, new), PR, HEAD_SHA)
        for invalid in ("quoted\n" + body, body + "\n" + body, body + "\n  - Blocking: defect"):
            with self.assertRaises(ValueError):
                gate.require_public_approval(invalid, PR, HEAD_SHA)


class RoundExtensionTests(unittest.TestCase):
    def test_extensions_apply_only_to_the_authorized_pr_urls(self):
        release = "https://github.com/sbaluja10/visceral/pull/97"
        document = "https://github.com/sbaluja10/visceral/pull/108"
        parser = "https://github.com/sbaluja10/visceral/pull/113"
        for url, limit in ((release, 9), (document, 4), (parser, 9), (PR, 3),
                           (parser + "0", 3), (parser.replace("sbaluja10", "other"), 3),
                           (release + "0", 3), (release.replace("sbaluja10", "other"), 3),
                           (document + "0", 3), (document.replace("sbaluja10", "other"), 3)):
            for number in range(3, 11):
                with self.subTest(url=url, number=number):
                    payload = {"pr": url, "round": number, "reviews": make_passing_panel()}
                    with tempfile.TemporaryDirectory() as directory:
                        source, output = Path(directory) / "input.json", Path(directory) / "report.md"
                        source.write_text(json.dumps(payload), encoding="utf-8")
                        with redirect_stdout(io.StringIO()):
                            code = gate.main(["--input", str(source), "--pr", url, "--head-sha", HEAD_SHA,
                                              "--round", str(number), "--markdown-out", str(output)])
                        self.assertEqual(code, int(number > limit))
                        body = output.read_text(encoding="utf-8").rstrip()
                    self.assertIn(f"{number} / {limit}", body)
                    if number > limit:
                        with self.assertRaises(ValueError):
                            gate.require_public_approval(body, url, HEAD_SHA)
                    else:
                        gate.require_public_approval(body, url, HEAD_SHA)
                        for bad in (body.replace(f"{number} / {limit}", f"{limit + 1} / {limit}"),
                                    body.replace(f"{number} / {limit}", f"{number} / {limit + 1}"),
                                    body.replace("9.5 / 10 |", "9.4 / 10 |"),
                                    body.replace(" | 0 | PASS", " | 1 | PASS")):
                            with self.assertRaises(ValueError):
                                gate.require_public_approval(bad, url, HEAD_SHA)

    def test_extended_result_cannot_be_published_for_another_pr(self):
        url = "https://github.com/sbaluja10/visceral/pull/97"
        result = gate.evaluate_gate(make_passing_panel(), HEAD_SHA, round_num=9, pr_ref=url)
        with self.assertRaises(ValueError):
            gate.render_markdown(result, pr_ref=PR)
        body = gate.render_markdown(result, pr_ref=url).rstrip()
        with self.assertRaises(ValueError):
            gate.require_public_approval(body.replace(url, PR), PR, HEAD_SHA)
