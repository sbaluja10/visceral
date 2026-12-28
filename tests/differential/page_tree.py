"""Read an original, redistributable §§7.7.2–3 graph independently with pypdf."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import unittest

from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NullObject


def document(fragments, spare=b"12", file_field=b""):
    # One dictionary per line, in physical order. Supply only the envelope,
    # stream objects and a spare object to make the xref contiguous.
    data = b"%PDF-1.7\n"
    entries = {0: b"0000000000 65535 f \n"}
    for obj in [*fragments.splitlines(), b"5 0 obj " + spare,
                b"4 0 obj << /Length 2" + file_field + b" >>\nstream\n%\n\nendstream",
                b"9 1 obj << /Length 4 >>\nstream\nq Q\n\nendstream"]:
        number, generation, _ = obj.split(maxsplit=2)
        entries[int(number)] = b"%010d %05d n \n" % (len(data), int(generation))
        data += obj + b"\nendobj\n"
    xref = b"xref\n0 11\n" + b"".join(entries[i] for i in range(11))
    return data + xref + b"trailer\n<< /Root 1 0 R /Size 11 >>\nstartxref\n%d\n%%%%EOF\n" % len(data)


def identity(ref):
    return ref.idnum, ref.generation


class PageTree(unittest.TestCase):
    def test_stream_file_specification(self):
        fragments = (Path(__file__).parent.parent / "specification/page_tree.txt").read_bytes()
        for field, target in [(b" /F null", b"12"), (b" /F 5 0 R", b"null"), (b" /F 5 0 R", b"(external.pdf)")]:
            with self.subTest(field=field, target=target):
                pdf = PdfReader(BytesIO(document(fragments, target, field)), strict=True)
                stream = pdf.pages[2]["/Contents"]
                if target == b"(external.pdf)":
                    self.assertEqual(stream["/F"], "external.pdf")
                else:
                    self.assertIsInstance(stream["/F"], NullObject)
                    self.assertEqual(stream.get_data(), b"%\n")

    def test_null_root_parent(self):
        fragments = (Path(__file__).parent.parent / "specification/page_tree.txt").read_bytes()
        for parent in (b"null", b"5 0 R"):
            with self.subTest(parent=parent):
                variant = fragments.replace(b"/Count 3", b"/Count 3 /Parent " + parent)
                reader = PdfReader(BytesIO(document(variant, spare=b"null")), strict=True)
                root = reader.root_object["/Pages"]
                self.assertIsInstance(root["/Parent"], NullObject)
                self.assertEqual([identity(p.indirect_reference) for p in reader.pages], [(6, 4), (7, 0), (3, 0)])

    def test_nested_pages(self):
        fragments = (Path(__file__).parent.parent / "specification/page_tree.txt").read_bytes()
        self.assertEqual(sha256(fragments).hexdigest(),
                         "9bd3159abd33ab199800565daf0af17acf834b838637dfa22177845ae6306c41")
        pdf = document(fragments)
        self.assertEqual(sha256(pdf).hexdigest(),
                         "1afea71e565a6c408e5aa42541e8a5568fff49fcb830e34551e42ac7ae91f091")
        reader = PdfReader(BytesIO(pdf), strict=True)
        pages = list(reader.pages)
        self.assertEqual([identity(p.indirect_reference) for p in pages], [(6, 4), (7, 0), (3, 0)])
        self.assertEqual([p.rotation for p in pages], [-90, 0, 90])
        media = [-1.5, 0, 400, 500]
        crop = [5, 10, 300, 460]
        self.assertEqual([list(p.mediabox) for p in pages], [media, [0, 0, 600, 700], media])
        self.assertEqual([list(p.cropbox) for p in pages], [crop, crop, media])
        for index in (0, 2):
            self.assertEqual(identity(pages[index]["/Resources"].indirect_reference), (10, 0))
        self.assertIsInstance(pages[1].raw_get("/Resources"), DictionaryObject)
        self.assertIsNone(getattr(pages[1]["/Resources"], "indirect_reference", None))
        streams = pages[0].raw_get("/Contents")
        self.assertIsInstance(streams, ArrayObject)
        self.assertEqual([identity(s) for s in streams], [(9, 1), (4, 0)])
        # Preserve the raw payloads. A content parser can add newlines when joining an array.
        parts = [stream.get_object().get_data() for stream in streams]
        self.assertEqual(parts, [b"q Q\n", b"%\n"])
        self.assertEqual(parts, [pdf[636:640], pdf[585:587]])
        self.assertEqual(b"".join(parts), b"q Q\n%\n")
        self.assertNotIn("/Contents", pages[1])
        self.assertIsInstance(pages[2].raw_get("/Contents"), IndirectObject)
        self.assertEqual(identity(pages[2].raw_get("/Contents")), (4, 0))
        self.assertEqual(pages[2]["/Contents"].get_data(), b"%\n")


if __name__ == "__main__":
    unittest.main()
