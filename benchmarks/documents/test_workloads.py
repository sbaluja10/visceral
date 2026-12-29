"""Independent checks of the synthetic PDFs with the locked pypdf reference."""

from io import BytesIO
import unittest

from pypdf import PdfReader

from tests.differential.reference import instructions
from .workloads import workloads


class DocumentWorkloads(unittest.TestCase):
    def test_page_order_geometry_and_all_operations(self):
        cases = workloads()
        self.assertEqual([c.name for c in cases], [
            "hello", "hello-flate", "hello-xref", "hello-packed", "hello-reuse", "hello-linearized",
            "hello-linearized-stream", "hello-hybrid", "hello-linearized-row", "hello-packed-space", "hello-blank-line",
            "ledger", "ledger-flate", "ledger-png",
        ])
        for case in cases:
            reader = PdfReader(BytesIO(case.data), strict=True)
            self.assertEqual(reader.pdf_header, "%PDF-1.7")
            ledger = case.name.startswith("ledger")
            self.assertEqual(len(reader.pages), 24 if ledger else 1)
            for index, (page, expected) in enumerate(zip(reader.pages, case.pages, strict=True)):
                with self.subTest(case=case.name, page=index):
                    self.assertEqual(list(page.mediabox), [0, 0, expected.width, expected.height])
                    self.assertEqual(page["/Resources"]["/Font"]["/F1"]["/BaseFont"], "/Helvetica")
                    if ledger:
                        self.assertEqual(page.indirect_reference.idnum, 75 - 3 * index)
                        self.assertEqual(len(page["/Contents"]), 2)
                    operations = []
                    for line in expected.lines:
                        operations.extend([
                            ["BT", []], ["Tf", ["/F1", line.size]], ["Td", [line.x, line.y]],
                            ["Tj", [{"bytes": line.text.hex()}]], ["ET", []],
                        ])
                    self.assertEqual(len(operations), 120 if ledger else 5)
                    self.assertEqual(instructions(page.get_contents().get_data()), operations)
