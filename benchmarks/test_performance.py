"""Decision tests use deterministic samples and never time a test run."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import compare as native, wasm


def samples(ratios):
    return [dict(calls=100, elapsed=100 * ratio) for ratio in ratios]


def measurements():
    return [dict(name=c["name"], n=c["n"], base=samples([1] * 12), candidate=samples([1] * 12))
            for c in wasm.CASES]


class WasmTests(unittest.TestCase):
    def status(self, ratios):
        rows = measurements()
        rows[-1]["candidate"] = samples(ratios)
        return wasm.compare(rows)[-1]["status"]

    def test_fast_and_noisy(self):
        self.assertEqual(self.status([0.75] * 12), "ok")
        self.assertEqual(self.status([1, 1.02, 24.7] * 4), "ok")
        self.assertEqual(self.status([2.5, 2.5, 1] * 4), "investigate")

    def test_boundaries(self):
        self.assertEqual(self.status([1.06] * 12), "repeat")
        self.assertEqual(self.status([1.10] * 12), "investigate")
        self.assertEqual(self.status([1.99] * 12), "investigate")
        self.assertEqual(self.status([2] * 7 + [1.5] * 2 + [1] * 3), "regression")

    def test_paired_ratios_and_per_call_normalization(self):
        rows = measurements()
        rows[0]["base"] = samples([1, 2] * 6)
        rows[0]["candidate"] = [dict(calls=200, elapsed=t) for t in [200, 400] * 6]
        result = wasm.compare(rows)[0]
        self.assertEqual(result["median_ratio"], 1)
        self.assertEqual(result["base"]["p95_ms"], 2)

    def test_workload_inventory(self):
        rows = measurements()
        self.assertEqual(len({r["name"] for r in rows}), 9)
        for case in wasm.CASES:
            if case["stage"] == "tokenize":
                self.assertLessEqual(case["n"], wasm.MIB)
                self.assertEqual(case["n"] % case["width"], 0)
            else:
                self.assertLessEqual(case["n"], 8 * wasm.MIB)
        for invalid in ([], rows[:-1], rows + rows[:1], rows[:-1] + rows[:1]):
            with self.assertRaises(ValueError):
                wasm.compare(invalid)
        rows[0]["n"] += 1
        with self.assertRaises(ValueError):
            wasm.compare(rows)

    def test_incomplete_and_invalid_samples(self):
        rows = measurements()
        for bad in ([], samples([1] * 11), samples([1] * 13), samples([0] * 12),
                    samples([float("inf")] * 12), samples([float("nan")] * 12),
                    [dict(calls=0, elapsed=100)] * 12, [dict(calls=1, elapsed=1)] * 12):
            rows[0]["base"] = bad
            with self.assertRaises(ValueError):
                wasm.compare(rows)

    def test_exit_status_and_report_survive_regression_or_worker_error(self):
        rows = measurements()
        with tempfile.TemporaryDirectory() as folder, patch.object(wasm, "measure") as measure, \
                patch.object(wasm, "REPORT", Path(folder) / "report.json"), \
                patch("sys.argv", ["wasm"]), contextlib.redirect_stdout(io.StringIO()):
            measure.return_value = rows
            self.assertEqual(wasm.main(), 0)
            for row in (rows[0], rows[-1]):
                row["candidate"] = samples([24.7] * 12)
                self.assertEqual(wasm.main(), 1)
                self.assertIn("regression", wasm.REPORT.read_text())
                row["candidate"] = samples([1] * 12)
            measure.side_effect = RuntimeError("bad marks")
            with self.assertRaises(RuntimeError):
                wasm.main()
            self.assertEqual(json.loads(wasm.REPORT.read_text())["error"], "bad marks")


class NativeTests(unittest.TestCase):
    row = dict(name="test", bytes_per_iter=24, workload_sha256="abc",
               stats=dict(median_ns_per_iter=10, allocs_per_iter=1))

    def test_changed_input_or_timed_work_is_not_compared(self):
        for change in (dict(workload_sha256="def"), dict(workload_sha256=None), dict(bytes_per_iter=25)):
            result = native.compare([self.row], [self.row | change])["test"]
            self.assertNotIn("ratio", result)
        self.assertEqual(native.compare([self.row], [])["test"]["status"], "missing")
        self.assertEqual(native.compare([], [self.row])["test"]["status"], "new")

    def test_older_revision_builds_with_the_current_compiler(self):
        manifest = 'Package {\n    name: "visceral"%s\n    toolchain: "%s"\n}\n'
        with tempfile.TemporaryDirectory() as folder:
            head, base = Path(folder, "head"), Path(folder, "base")
            for root, pin in ((head, "0.0.28"), (base, "0.0.25")):
                (root / "playground/bridge").mkdir(parents=True)
                for name in ("package.blood", "playground/bridge/package.blood"):
                    (root / name).write_text(manifest % ("", pin))
                (root / "package.lock").write_text(pin)
            with patch.object(native, "ROOT", head):
                native.repin(base)
                for name in ("package.blood", "playground/bridge/package.blood", "package.lock"):
                    self.assertEqual((base / name).read_text(), (head / name).read_text())
                (base / "package.blood").write_text(manifest % ('\n    deps: ["new"]', "0.0.25"))
                with self.assertRaisesRegex(ValueError, "manifests differ"):
                    native.repin(base)

    def test_repeat_on_slowdown_or_allocations(self):
        for ns, allocs, expected in [(10, 1, False), (10.6, 1, True), (9, 2, True)]:
            candidate = dict(self.row, stats=dict(median_ns_per_iter=ns, allocs_per_iter=allocs))
            result = native.compare([self.row], [candidate])["test"]
            self.assertEqual(native.investigate(result), expected)

    def test_invalid_native_measurements(self):
        for payload in (dict(ok=True, benchmarks=[]), dict(ok=False, benchmarks=[self.row]),
                        dict(ok=True, benchmarks=[self.row, self.row]), dict(ok=True, benchmarks=[self.row])):
            with patch.object(native, "run", return_value=json.dumps(payload)), self.assertRaises(ValueError):
                native.measure(native.ROOT)

    def test_native_sample_validation(self):
        stats = dict(self.row["stats"], samples=30, p95_ns_per_iter=11)
        row = dict(self.row, batch_ns=[500] * 30, stats=stats)
        with patch.object(native, "workloads", return_value={"test": "abc"}), \
                patch.object(native, "batches", return_value=[["example.blood"]]):
            for bad in (dict(row, batch_ns=[500] * 29), dict(row, stats=stats | {"samples": 0}),
                        dict(row, stats=stats | {"median_ns_per_iter": float("nan")}),
                        dict(row, stats=stats | {"p95_ns_per_iter": float("inf")}),
                        dict(row, stats=stats | {"allocs_per_iter": -1})):
                payload = json.dumps(dict(ok=True, benchmarks=[bad]))
                with patch.object(native, "run", return_value=payload), self.assertRaisesRegex(ValueError, "Invalid measurements"):
                    native.measure(native.ROOT)

    def test_native_names_follow_the_declared_namespace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            features = root / "benchmarks/features"
            features.mkdir(parents=True)
            for name in ("benchmarks", "extraction"):
                (features / f"{name}.blood").write_text(
                    f"namespace visceral.{name}\n\npub fn bench_sample() {{}}\n")
            self.assertEqual(set(native.workloads(root)), {
                "visceral.benchmarks.bench_sample", "visceral.extraction.bench_sample",
            })
            row = dict(self.row, name="visceral.benchmarks.bench_sample")
            with patch.object(native, "run", return_value=json.dumps(dict(ok=True, benchmarks=[row]))):
                with self.assertRaisesRegex(ValueError, r"Unmeasured native benchmarks: .*visceral\.extraction\.bench_sample"):
                    native.measure(root)

    def test_native_batches_keep_files_intact_and_measure_each_name_once(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            features = root / "benchmarks/features"
            features.mkdir(parents=True)
            names = []
            for letter, size in (("c", 1), ("a", 127), ("b", 2)):
                functions = [f"bench_{letter}{i}" for i in range(size)]
                names.extend(f"visceral.{name}" for name in functions)
                (features / f"{letter}.blood").write_text(
                    "namespace visceral\n" + "".join(f"pub fn {name}() {{}}\n" for name in functions))
            self.assertEqual(list(native.batches(root)), [
                ["benchmarks/features/a.blood"], ["benchmarks/features/b.blood", "benchmarks/features/c.blood"]])

            def payload(keys):
                stats = dict(self.row["stats"], samples=30, p95_ns_per_iter=11)
                return json.dumps(dict(ok=True, benchmarks=[
                    dict(self.row, name=name, batch_ns=[500] * 30, stats=stats) for name in keys]))

            first = payload(names[1:128])
            second = [names[0], *names[128:]]
            with patch.object(native, "run", side_effect=[first, payload(second)]) as calls:
                rows = native.measure(root)
                self.assertCountEqual([row["name"] for row in rows], names)
                self.assertEqual([list(c.args[7:]) for c in calls.call_args_list], list(native.batches(root)))
            with patch.object(native, "run", side_effect=[first, payload(second + [names[1]])]):
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    native.measure(root)
            with patch.object(native, "run", side_effect=[first, payload(second[1:])]):
                with self.assertRaisesRegex(ValueError, "Unmeasured"):
                    native.measure(root)

    def test_native_commands_use_all_batches_with_the_requested_settings(self):
        groups = [["first.blood"], ["second.blood", "third.blood"]]
        for mode, flags in (("--bench", []), ("--smoke", ["--samples", "8", "--warmup-ms", "30", "--min-ms", "60"])):
            with self.subTest(mode=mode), patch("sys.argv", ["compare", mode]), \
                    patch.object(native, "batches", return_value=groups), patch.object(native.subprocess, "run") as run:
                native.main()
                self.assertEqual([c.args[0] for c in run.call_args_list],
                                 [["blood", "--frozen", "bench", *flags, *paths] for paths in groups])
                self.assertTrue(all(c.kwargs["check"] for c in run.call_args_list))

    def test_native_batches_reject_empty_and_oversized_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "benchmarks/features/many.blood"
            path.parent.mkdir(parents=True)
            path.write_text("namespace visceral\n")
            with self.assertRaisesRegex(ValueError, "No native benchmarks"):
                list(native.batches(root))
            path.write_text("namespace visceral\n" + "".join(f"pub fn bench_x{i}() {{}}\n" for i in range(129)))
            with self.assertRaisesRegex(ValueError, "Split"):
                list(native.batches(root))

    def test_native_inventory_requires_one_namespace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            feature = root / "benchmarks/features/example.blood"
            feature.parent.mkdir(parents=True)
            for header in ("", "namespace a\nnamespace b\n"):
                feature.write_text(header + "pub fn bench_sample() {}")
                with self.assertRaisesRegex(ValueError, "Expected one benchmark namespace"):
                    native.workloads(root)

    def test_same_size_fixture_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            feature = root / "benchmarks/features/plain.blood"
            fixture = root / "fixtures/synthetic/streams.blood"
            feature.parent.mkdir(parents=True)
            fixture.parent.mkdir(parents=True)
            feature.write_text("namespace visceral.benchmarks\n\npub fn bench_plain() { visceral.samples.hello() }")
            fixture.write_text("abc")
            before = native.workloads(root)
            fixture.write_text("xyz")
            self.assertNotEqual(before, native.workloads(root))

    def test_encoding_and_index_fixture_digests(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            features = root / "benchmarks/features"
            features.mkdir(parents=True)
            for name in ("encoding_metadata", "index_compatibility"):
                source = native.ROOT / "benchmarks/features" / f"{name}.blood"
                (features / source.name).write_bytes(source.read_bytes())
            fixtures = ("fixtures/synthetic/encoding_metadata.blood", "fixtures/synthetic/type3_marked.blood",
                        "tests/specification/index_compatibility_tests.blood")
            for name in (*fixtures, "fixtures/synthetic/page_text.blood", "fixtures/synthetic/reader.blood"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("abc")
            for name in fixtures:
                with self.subTest(name=name):
                    before = native.workloads(root)
                    (root / name).write_text("xyz")
                    after = native.workloads(root)
                    changed = {key.split(".")[-1] for key in before if before[key] != after[key]}
                    expected = ({"bench_index_compatibility"} if name.startswith("tests/") else
                                {"bench_encoding_metadata_direct", "bench_encoding_metadata_indirect",
                                 "bench_encoding_metadata_signed", "bench_encoding_metadata_hex"})
                    self.assertEqual(changed, expected)
