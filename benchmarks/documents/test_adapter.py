"""Exercise the native worker, the ABI probe and the current Blood parser."""

from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from .runner import Adapter, HERE, build_adapter, build_worker, execute, metrics, visceral_adapter
from .workloads import Line, Page, Workload, workloads


class VisceralDocuments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        root = Path(scratch.name)
        cls.worker = build_worker(root)
        cls.adapter = visceral_adapter(root)
        cls.cases = workloads()
        cls.ledger = next(case for case in cls.cases if case.name == "ledger")

    def test_native_documents(self):
        for case in self.cases:
            for stage in ("open", "pages", "operations", "objects"):
                with self.subTest(case=case.name, stage=stage):
                    row = execute(self.worker, self.adapter, case, stage)
                    self.assertEqual(row["status"], "unsupported" if stage == "objects" else "checked")

    def test_open_reads_header_and_declared_count_and_requires_xref(self):
        for old, new, error in [
            (b"%PDF-1.7", b"%PDF-1.6", "word 0: expected 17, got 16"),
            (b"/Count 24", b"/Count 23", "word 1: expected 24, got 23"),
            (b"startxref", b"startxreF", "expected 2 words, got 0"),
        ]:
            with self.subTest(field=old), self.assertRaisesRegex(ValueError, error):
                case = replace(self.ledger, data=self.ledger.data.replace(old, new))
                execute(self.worker, self.adapter, case, "open")

    def test_last_page_changes_are_observed_only_at_the_relevant_stage(self):
        for old, new, earlier, stage, error in [
            (b"603 777", b"604 777", "open", "pages", "word 48: expected 603, got 604"),
            (rb"Entry \(23/22\)", rb"Entry \(23/42\)", "pages", "operations", "word .*expected 50, got 52"),
        ]:
            with self.subTest(stage=stage):
                case = replace(self.ledger, data=self.ledger.data.replace(old, new))
                self.assertEqual(execute(self.worker, self.adapter, case, earlier)["status"], "checked")
                with self.assertRaisesRegex(ValueError, error):
                    execute(self.worker, self.adapter, case, stage)

    def test_short_output_rejects_partial_records(self):
        pages = self.ledger.pages
        shorter = replace(pages[-1], lines=pages[-1].lines[:-1])
        for stage, expected in [("pages", pages[:-1]), ("operations", (*pages[:-1], shorter))]:
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "words, got 0"):
                execute(self.worker, self.adapter, replace(self.ledger, pages=expected), stage)

    def test_missing_advertised_stage_fails(self):
        adapter = replace(self.adapter, unsupported={})
        with self.assertRaisesRegex(ValueError, "Unexpected stage availability: visceral/objects"):
            execute(self.worker, adapter, self.ledger, "objects")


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
