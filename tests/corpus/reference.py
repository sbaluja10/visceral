"""Strict pypdf worker. Read exactly one file from stdin, emit only page descriptors."""

from io import BytesIO
import json
import sys

from pypdf import PdfReader, apply_configuration
from pypdf.errors import LimitReachedError, PyPdfError
from pypdf.generic import ArrayObject, NullObject, StreamObject


def identity(ref):
    return [ref.idnum, ref.generation]


def describe(data):
    reader = PdfReader(BytesIO(data), strict=True)
    if reader.is_encrypted:
        return "unsupported"
    rows = []
    remaining = 8192
    for page in reader.pages:
        if len(rows) >= 4096:
            return "limit"
        contents = page.get("/Contents")
        streams = []
        if contents is not None:
            contents = contents.get_object()
            if isinstance(contents, ArrayObject):
                streams = contents
            elif isinstance(contents, StreamObject):
                streams = [contents.indirect_reference]
            elif not isinstance(contents, NullObject):
                return "rejected"
        remaining -= len(streams)
        if remaining < 0:
            return "limit"
        rotation = page.rotation
        if not isinstance(rotation, int):
            return "rejected"
        resources = getattr(page["/Resources"], "indirect_reference", None)
        rows.append([
            identity(page.indirect_reference), identity(page.raw_get("/Parent")), rotation,
            list(page.mediabox), list(page.cropbox),
            None if resources is None else identity(resources), [identity(s) for s in streams],
        ])
    return rows


if __name__ == "__main__":
    with apply_configuration(page_tree_maximum_entries=4096, page_tree_maximum_depth=128,
                             maximum_declared_stream_length=16 << 20):
        try:
            result = describe(sys.stdin.buffer.read((16 << 20) + 1))
            print(result if isinstance(result, str) else json.dumps(result, allow_nan=False))
        except (LimitReachedError, MemoryError):
            print("limit")
        except (PyPdfError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
            print("rejected")
