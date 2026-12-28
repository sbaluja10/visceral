"""Strict pypdf worker. Read exactly one file from stdin, emit only page descriptors."""

from io import BytesIO
import json
import sys

from pypdf import PdfReader, apply_configuration
from pypdf.errors import LimitReachedError, PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, NullObject, StreamObject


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
        # Array entries can name aliases or non-streams. Compare the resolved
        # stream's identity only after charging every occurrence to the budget.
        identities = []
        for ref in streams:
            stream = ref.get_object()
            if not isinstance(stream, StreamObject):
                return "rejected"
            identities.append(identity(stream.indirect_reference))
        rotation = page.rotation
        if not isinstance(rotation, int):
            return "rejected"
        resources = page["/Resources"]
        if not isinstance(resources, DictionaryObject) or isinstance(resources, StreamObject):
            return "rejected"
        resource_ref = getattr(resources, "indirect_reference", None)
        rows.append([
            identity(page.indirect_reference), identity(page.raw_get("/Parent")), rotation,
            list(page.mediabox), list(page.cropbox),
            None if resource_ref is None else identity(resource_ref), identities,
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
