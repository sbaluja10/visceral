"""Exercise selection without changing a checkout or running the selected jobs."""

from contextlib import redirect_stdout
from io import StringIO
import subprocess
import unittest
from unittest.mock import patch

from tests.ci import preflight


class Preflight(unittest.TestCase):
    def test_text_worker_also_exercises_character_measurement(self):
        commands = preflight.commands(["tests/text_corpus/runner.py"])
        suite, = [cmd for cmd in commands if "unittest" in cmd]
        self.assertIn("tests.ci.test_coverage", suite)
        self.assertIn("tests.text_corpus.test_runner", suite)

    def test_branch_index_worktree_and_untracked_are_independent(self):
        outputs = [b"abc\n", b"def\n", b"src/old.blood\0docs/new.md\0", b"src/new.blood\0",
                   b"docs/new.md\0", b"docs/two\nlines.md\0"]
        with patch.object(preflight, "git", side_effect=outputs) as git, redirect_stdout(StringIO()):
            self.assertEqual(preflight.changed_paths("base"), [
                "docs/new.md", "docs/two\nlines.md", "src/new.blood", "src/old.blood"])
        base, head, branch, staged, unstaged, new = [call.args for call in git.call_args_list]
        self.assertEqual(base, ("merge-base", "--all", "--", "base", "HEAD"))
        self.assertEqual(head, ("rev-parse", "HEAD"))
        self.assertEqual(branch[-3:], ("abc", "def", "--"))
        self.assertIn("--cached", staged)
        self.assertNotIn("--cached", unstaged)
        for args in (branch, staged, unstaged):
            self.assertIn("--no-renames", args)
        self.assertIn("--others", new)
        self.assertIn("--exclude-standard", new)

    def test_unknown_and_missing_or_ambiguous_baseline_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "mystery"):
            preflight.commands(["README.md", "mystery"])
        for result in (subprocess.CalledProcessError(1, "git"), b"", b"a\nb\n"):
            with patch.object(preflight, "git", side_effect=[result]), self.assertRaisesRegex(
                    SystemExit, "BASE"):
                preflight.main()

    def test_selective_checks_and_deduplication(self):
        docs = preflight.commands(["docs/example.md"])
        self.assertEqual(len(docs), 1)
        self.assertIn("tests.review.test_inventory", docs[0])
        paths = ["src/a.blood", "tests/verification/b.blood", "benchmarks/compare.py",
                 "tests/ci/verify_merge.py", "tests/text_corpus/runner.py", "tests/review/inventory.py"]
        commands = preflight.commands(paths)
        self.assertEqual(commands, preflight.commands(reversed(paths)))
        self.assertEqual(commands.count(("blood", "--frozen", "check")), 1)
        self.assertIn(("blood", "--frozen", "lint"), commands)
        self.assertIn(("make", "test-review-gate"), commands)
        unit, = [cmd for cmd in commands if "unittest" in cmd]
        for suite in ("tests.ci.test_verify_merge", "tests.ci.test_preflight", "tests.ci.test_fuzz",
                      "benchmarks.test_performance", "tests.text_corpus.test_runner"):
            self.assertIn(suite, unit)

    def test_production_packaging_and_workflows_check_release_boundaries(self):
        for path in ("playground/production.py", "playground/production.css",
                     ".github/workflows/main.yml", ".github/workflows/release.yml"):
            self.assertTrue(any("tests.ci.test_release" in cmd for cmd in preflight.commands([path])))

    def test_python_distribution_checks_sources_and_accepts_metadata(self):
        paths = ["python/visceral_pdf/__init__.py", "python/hatch_build.py", "python/pyproject.toml"]
        commands = preflight.commands(paths)
        compile_python, = [cmd for cmd in commands if "py_compile" in cmd]
        self.assertEqual(list(compile_python[3:]), sorted(paths[:2]))

    def test_local_syntax_checks_skip_deleted_files(self):
        commands = preflight.commands(["playground/app.js", "playground/gone.js", "tests/ci/preflight.py",
                                       "tests/ci/gone.py", ".github/workflows/full-corpus.yml"])
        self.assertIn(("node", "--check", "playground/app.js"), commands)
        self.assertFalse(any("gone." in arg for command in commands for arg in command))
        compile_python, = [cmd for cmd in commands if "py_compile" in cmd]
        self.assertIn("tests/ci/preflight.py", compile_python)
        unit, = [cmd for cmd in commands if "unittest" in cmd]
        self.assertIn("tests.ci.test_coverage", unit)

    def test_repeats_rerun_checks_and_propagate_failure(self):
        with patch.object(preflight, "changed_paths", return_value=["README.md"]), \
                patch.object(subprocess, "run") as run, redirect_stdout(StringIO()):
            preflight.main()
            run.side_effect = subprocess.CalledProcessError(1, "check")
            with self.assertRaisesRegex(SystemExit, "Preflight failed"):
                preflight.main()
            self.assertEqual(run.call_count, 2)
            self.assertTrue(run.call_args.kwargs["check"])
