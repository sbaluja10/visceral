"""Keep coverage floors stable when new tests are added. Review deliberate reductions."""

from pathlib import Path
import re
import shlex
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.review import inventory
from tests.review.inventory import ROOT


class Checkout(unittest.TestCase):
    def test_documentation_links(self):
        self.assertEqual(list(inventory.broken_links(ROOT)), [])

    def test_native_benchmarks(self):
        self.assertGreaterEqual(inventory.check_benchmarks(ROOT), 40)

    def test_python_discovery(self):
        # Load the standard-library suites from make test without running their fixtures.
        commands = [shlex.join(cmd[3:]) for cmd in inventory.make_commands((ROOT / "Makefile").read_text(), "test")
                    if cmd[:3] == ["python3", "-m", "unittest"]]
        floors = {
            "benchmarks.documents.test_adapter": 9,
            "benchmarks.test_performance": 13,
            ".agents/skills/pr-multi-model-review/scripts": 28,
            "tests/review": 21,
        }
        for suite, minimum in floors.items():
            with self.subTest(suite=suite):
                selected = [cmd for cmd in commands if suite in cmd]
                self.assertEqual(len(selected), 1, f"Expected one unittest selection for {suite}")
                self.assertGreaterEqual(inventory.python_count(selected[0]), minimum)

    def test_blood_selections(self):
        inventory.check_blood_commands((ROOT / "Makefile").read_text())
        tests = ROOT / "tests"
        sources = [path.read_text() for folder in (tests, ROOT / "examples")
                   for path in folder.rglob("*.blood")]
        rows = re.findall(r'^(?:@tag\("([^"]+)"\)\s+)?test "([^"]+)"(.*)', "\n".join(sources), re.M)
        standard = [args for tag, _, args in rows if tag not in {"assurance", "verification"}]
        self.assertGreaterEqual(len(standard), 264)
        self.assertGreaterEqual(sum("std.Tape" in args for args in standard), 39)
        assurance = [name for tag, name, _ in rows if tag == "assurance"]
        self.assertGreaterEqual(len(assurance), 6)
        filters = [key for path in tests.glob("*/*.py") for key in inventory.assurance_filters(path.read_text())]
        inventory.check_assurance(assurance, filters)


class NegativeControls(unittest.TestCase):
    def test_narrowed_blood_selection(self):
        makefile = (ROOT / "Makefile").read_text()
        for goal, command in (("test", "test --skip-tag"), ("fuzz", "test --engine vm --fuzz")):
            narrowed = makefile.replace(command, command.replace("test ", "test -k 'boundary walkthrough' "), 1)
            self.assertNotEqual(makefile, narrowed)
            with self.subTest(goal=goal), self.assertRaisesRegex(ValueError, f"make {goal}"):
                inventory.check_blood_commands(narrowed)

    def test_omitted_assurance_runner(self):
        makefile = (ROOT / "Makefile").read_text()
        for runner in ("differential/ascii85.py", "specification/iso_tables.py", "verification/report.py"):
            reduced = makefile.replace(f"$(PYTHON) tests/{runner}", "true")
            with self.subTest(runner=runner), self.assertRaisesRegex(ValueError, "must run"):
                inventory.check_blood_commands(reduced)

    def test_local_links(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            doc = root / "guide.md"
            doc.write_text("## 1. Run `tests`\n[ok](#1-run-tests) [web](https://example.org)\n"
                           "```md\n[example](missing)\n```\n[bad](#lost) [file](gone.md)\n")
            (root / "next.md").write_text("[chapter](guide.md#1-run-tests) [bad](guide.md#wrong)")
            self.assertEqual(list(inventory.broken_links(root)), [
                "guide.md:6 #lost", "guide.md:6 gone.md", "next.md:1 guide.md#wrong",
            ])

    def test_registration_in_wrong_namespace(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "benchmarks/features"
            directory.mkdir(parents=True)
            (directory / "feature.blood").write_text("namespace visceral.extraction\npub fn bench_x() {}")
            with patch.object(inventory.compare, "workloads", return_value={"visceral.benchmarks.bench_x": ""}):
                with self.assertRaisesRegex(ValueError, r"visceral\.extraction\.bench_x"):
                    inventory.check_benchmarks(root)

    def test_failed_and_empty_discovery(self):
        with self.assertRaisesRegex(ValueError, "Failed"):
            inventory.python_count("tests.review.missing_suite")
        with self.assertRaisesRegex(ValueError, "Missing"):
            inventory.python_count("")
        with self.assertRaisesRegex(ValueError, "Empty"):
            inventory.python_count("discover -s tests/review -p missing_*.py")

    def test_missing_or_ambiguous_filter(self):
        for filters in ([], [""], ["lost"], ["test"], ["test A", "test A"]):
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                inventory.check_assurance(["test A", "test B"], filters)
