"""Optional native negative control. Requires both pinned libraries."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .runner import build_worker, execute, reference_adapter
from .workloads import ledger


class DocumentEngines(unittest.TestCase):
    def test_late_content_change_preserves_geometry_but_fails_preflight(self):
        case = ledger(False)
        altered = case.data.replace(rb"Entry \(23/22\)", rb"Entry \(23/42\)")
        self.assertNotEqual(case.data, altered)
        self.assertEqual(len(case.data), len(altered))
        bad = replace(case, data=altered)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            worker = build_worker(directory)
            for name, stage in (("mupdf", "operations"), ("pdfium", "objects")):
                with self.subTest(engine=name):
                    adapter = reference_adapter(directory, name)
                    self.assertEqual(execute(worker, adapter, bad, "pages")["status"], "checked")
                    with self.assertRaisesRegex(ValueError, "iteration 0 word .*expected 50, got 52"):
                        execute(worker, adapter, bad, stage)
