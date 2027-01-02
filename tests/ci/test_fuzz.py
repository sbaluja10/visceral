"""The hosted split must cover the same selection as make fuzz."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from tests.ci import fuzz

ROOT = Path(__file__).resolve().parents[2]


class FuzzTests(unittest.TestCase):
    def test_partition_is_complete_and_independent_of_discovery_order(self):
        choices = [{"name": f"new.namespace.{i}", "path": "tests/fuzz/new.blood" if i % 2 else "src/new.blood"}
                   for i in range(83)]
        parts = fuzz.partition(choices, 12)
        self.assertEqual(parts, fuzz.partition(reversed(choices), 12))
        self.assertEqual(len(parts), 12)
        self.assertTrue(all(parts))
        self.assertCountEqual([name for part in parts for name in part], [x["name"] for x in choices])
        for invalid in [[], choices + choices[:1]]:
            with self.assertRaises(ValueError):
                fuzz.partition(invalid, 12)

    def test_matrix_runs_each_name_once_with_local_flags(self):
        names = [f"visceral.tests.λ {i}" for i in range(97)]
        listing = dict(ok=True, refused=0, omitted=0, skipped=0, listed=len(names),
                       choices=[dict(name=n, path="tests/fuzz/cff_tests.blood") for n in names])

        def execute(args, **kwargs):
            selected = args[args.index("--exact") + 1:]
            choices = [dict(name=n, observation=dict(stop="Complete", ran=1000, engine="vm", steps=5))
                       for n in selected[1::2]]
            result = dict(ok=True, refused=0, omitted=0, executed=len(choices), passed=len(choices),
                          choices=choices, exclusions=[])
            return subprocess.CompletedProcess(args, 0, json.dumps(result))

        skip = ["--skip-tag", "verification", "--skip-tag", "assurance"]
        with patch.object(subprocess, "check_output", return_value=json.dumps(listing)) as discover, \
                patch.object(subprocess, "run", side_effect=execute) as run, redirect_stdout(StringIO()) as output:
            for shard in range(1, 5):
                fuzz.main(shard, 4)
                discover.assert_called_with(["blood", "--frozen", "--json", "test", "--list", *skip])
            self.assertEqual(run.call_count, 12)
            lines = iter(output.getvalue().splitlines())
            for _ in range(run.call_count):
                count = int(next(lines).split()[0])
                for _ in range(count):
                    self.assertTrue(next(lines).endswith("5 VM steps"))
            self.assertEqual(list(lines), [])
            seen = []
            for call in run.call_args_list:
                args = call.args[0]
                self.assertEqual(args[:4], ["blood", "--frozen", "--json", "--db"])
                self.assertEqual(args[5:15], ["test", "--engine", "vm", "--fuzz", "1000", *skip, "--exact"])
                self.assertEqual(set(args[15::2]), {"-k"})
                seen.extend(args[16::2])
            self.assertCountEqual(seen, names)
            listing["omitted"] = 1
            discover.return_value = json.dumps(listing)
            with self.assertRaises(ValueError):
                fuzz.main(1, 4)

    def test_only_non_seeded_exclusions_are_allowed(self):
        result = dict(ok=True, executed=1, passed=1, refused=0, omitted=0,
                      choices=[dict(name="a", observation=dict(stop="Complete", ran=1000, engine="vm"))],
                      exclusions=[dict(name="b", why="not a seeded test")])
        names = ["a", "b"]
        fuzz.validate(result, names, 1000)
        for change in [dict(ok=False), dict(executed=0), dict(passed=0), dict(refused=1), dict(omitted=1),
                       dict(exclusions=[]), dict(exclusions=[dict(name="b", why="filtered")]),
                       dict(choices=result["choices"] * 2), dict(choices=[])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                fuzz.validate(result | change, names, 1000)
        for change in [dict(stop="Timeout"), dict(ran=999), dict(engine="native")]:
            choice = dict(name="a", observation=result["choices"][0]["observation"] | change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                fuzz.validate(result | dict(choices=[choice]), names, 1000)

    def test_hosted_recipe_retains_all_assurance_checks_and_case_count(self):
        # An outer make or the developer's shell may override the default.
        env = {k: v for k, v in os.environ.items() if k not in
               {"FUZZ_CASES", "MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS"}}

        def commands(target):
            return subprocess.check_output(["make", "-Bn", target, "PYTHON=python3"], cwd=ROOT,
                                           env=env, text=True).splitlines()
        local = commands("fuzz")
        self.assertEqual(commands("fuzz-assurance"), local[:-1])
        self.assertIn("--fuzz 1000 ", local[-1])
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("- if: matrix.shard == 1\n        run: make fuzz-assurance", workflow)
        self.assertIn("run: python tests/ci/fuzz.py ${{ matrix.shard }} ${{ strategy.job-total }}", workflow)
        self.assertEqual(fuzz.CASES, 1000)
