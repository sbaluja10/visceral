"""Check the hosted review decision without writing to GitHub."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import check_review_gate as gate
import review_status as status
from test_check_review_gate import HEAD_SHA, OTHER_SHA, make_passing_panel

PR = "https://github.com/demo/repo/pull/5"


class ReviewStatus(unittest.TestCase):
    def setUp(self):
        result = gate.evaluate_gate(make_passing_panel(), HEAD_SHA, round_num=2)
        self.report = dict(id=10, user={"id": 12}, html_url=PR + "#issuecomment-10",
                           created_at="2026-12-29", updated_at="2026-12-29",
                           body=gate.render_markdown(result, pr_ref=PR).replace("\n", "\r\n"))

    def test_require_latest_unedited_owner_report_for_this_pr_and_head(self):
        unrelated = dict(self.report, id=11, body="Additional notes")
        forged = dict(self.report, id=12, user={"id": 13})
        self.assertEqual(status.decision([forged, unrelated], 12, PR, HEAD_SHA)[0], "pending")
        self.assertEqual(status.decision([self.report, unrelated, forged], 12, PR, HEAD_SHA)[0], "success")
        for url, head in [(PR, OTHER_SHA), (PR + "0", HEAD_SHA)]:
            self.assertEqual(status.decision([self.report], 12, url, head)[0], "failure")
        for change in [dict(updated_at="2026-12-30"), dict(body="## Astra PR Review Gate: FAILED")]:
            newest = dict(self.report, id=14, **change)
            self.assertEqual(status.decision([newest, self.report], 12, PR, HEAD_SHA)[0], "failure")

    def test_publish_on_live_head_and_follow_pagination(self):
        pr = dict(state="open", base=dict(ref="main"), head=dict(sha=HEAD_SHA), html_url=PR)
        env = dict(GITHUB_REPOSITORY="demo/repo", PR_NUMBER="5", GITHUB_REPOSITORY_OWNER_ID="12")
        with patch.dict(os.environ, env), patch.object(status.subprocess, "run") as post, \
                patch.object(status.subprocess, "check_output", side_effect=[json.dumps(pr), json.dumps([[], [self.report]])]):
            status.main()
            self.assertIn(f"repos/demo/repo/statuses/{HEAD_SHA}", post.call_args.args[0])
            result = json.loads(post.call_args.kwargs["input"])
            self.assertEqual((result["state"], result["context"]), ("success", "Astra approval"))
            self.assertEqual(result["target_url"], self.report["html_url"])

    def test_main_ruleset_requires_the_actions_status_and_direct_merge(self):
        root = Path(__file__).resolve().parents[4]
        ruleset = json.loads((root / ".github/review-ruleset.json").read_text())
        self.assertEqual(ruleset["conditions"]["ref_name"], {"include": ["refs/heads/main"], "exclude": []})
        self.assertEqual(ruleset["bypass_actors"], [])
        rules = {r["type"]: r["parameters"] for r in ruleset["rules"]}
        self.assertEqual(rules["pull_request"]["allowed_merge_methods"], ["merge"])
        self.assertEqual(rules["required_status_checks"]["required_status_checks"],
                         [{"context": status.CONTEXT, "integration_id": 15368}])
