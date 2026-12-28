"""Exercise the worker and the Blood ABI without a whole-file implementation."""

from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from .runner import Adapter, HERE, build_adapter, build_worker, execute, metrics
from .workloads import Line, Page, Workload


class DocumentAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.worker = build_worker(cls.root)
        shutil.copytree(HERE / "probe", cls.root / "probe")
        subprocess.run(["blood", "build", "probe", "--release", "--emit", "cdylib", "-o", "probe.so"],
                       cwd=cls.root / "probe", env={**os.environ, "BLOOD_THREADS": "1"}, check=True)
        cls.probe = Adapter("probe", cls.root / "probe/probe.so", None, {})

    def test_blood_slices_stages_and_operand_validation(self):
        # Hand-authored stage byte then one byte per output word. No PDF here.
        page = Page(20, 30, (Line(12, 2, 3, b"A"),))
        data = bytes([4, 17, 1, 20, 30, 5, 1, 2, 2, 70, 49, 12, 3, 2, 3, 4, 1, 65, 5])
        case = Workload("echo", data, (page,))
        row = execute(self.worker, self.probe, case, "operations")
        self.assertEqual(row["status"], "checked")
        self.assertEqual(row["samples_ns"], [])
        self.assertNotIn("median_ns", row)
        self.assertIsNone(row["allocations"])
        self.assertGreater(row["peak_rss_bytes"], 0)
        self.assertEqual(execute(self.worker, self.probe, case, "objects")["status"], "unsupported")
        for malformed, error in [(data[:-1], "expected 18 words, got 17"),
                                 (data[:-2] + b"B\x05", "expected 65, got 66"),
                                 (data + b"!", "expected 18 words, got 0")]:
            with self.assertRaisesRegex(ValueError, error):
                execute(self.worker, self.probe, replace(case, data=malformed), "operations")

    def test_native_timer_with_byte_echo_only(self):
        # Run the timer and JSON path on enough bytes to exceed one clock tick.
        line = Line(10, 5, 9, b"x" * 200)
        page = Page(50, 60, (line,) * 40)
        case = Workload("timer", b"", (page,))
        data = b"\x04" + case.expected("operations")[::4]
        row = execute(self.worker, self.probe, replace(case, data=data), "operations",
                      warmups=2, samples=3)
        self.assertEqual(row["status"], "measured")
        self.assertEqual(len(row["samples_ns"]), 3)
        self.assertEqual(row["p95_ns"], max(row["samples_ns"]))

    def test_later_iteration_cannot_reuse_previous_output(self):
        source = self.root / "lazy.c"
        source.write_text("""
#include "adapter.h"
uint32_t document_init_v1(void) { return OPEN; }
void document_drop_v1(void) {}
uint64_t document_run_v1(uint32_t stage, const uint8_t *pdf, size_t bytes,
                         uint32_t *words, size_t capacity) {
    static unsigned calls;
    if (++calls <= pdf[0]) {
        words[0] = 17;
        words[1] = 1;
    }
    return 2;
}
""")
        adapter = Adapter("lazy", build_adapter(self.root, source, HERE), None, {})
        for limit in (1, 2, 3):
            with self.assertRaisesRegex(ValueError, f"iteration {limit} word 0"):
                case = Workload("lazy", bytes([limit]), (Page(20, 30, ()),))
                execute(self.worker, adapter, case, "open", warmups=1, samples=2)

    def test_statistics(self):
        result = metrics(list(range(20, 0, -1)), 42)
        self.assertEqual(result["median_ns"], 10.5)
        self.assertEqual(result["p95_ns"], 19)
        self.assertEqual(result["documents_per_second"], 1e9 / 10.5)
        self.assertEqual(result["input_bytes_per_second"], 4e9)
        with self.assertRaises(ValueError):
            metrics([0], 1)
