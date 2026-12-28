"""Fetch only the public C declarations missing from the pinned PDFium wheel."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

DIRECTORY = Path(".benchmarks/pdfium-headers")
COMMIT = "5f9b5daac01fad24c0d6604d120922ce10a7b910"
HEADERS = {
    "fpdfview.h": "bb9e359d39c132807f731dd2b3c8d5b29dc311f2127aee8f206b5f2ef06f7cc2",
    "fpdf_edit.h": "99038c487dd9218e3ea0e9ad3db7ced5b4001d0038461c8d7e9dc94a40ee245f",
    "fpdf_text.h": "4682f8553dc1d29bbee95cdcddefebbd96522c5be654807906240f8571593726",
    "fpdf_sysfontinfo.h": "ca596613053f4f168acafe0c9469c83a7ef94eb6cb5e59fe5e959308d428d90e",
}


def check(name, data):
    if sha256(data).hexdigest() != HEADERS[name]:
        raise ValueError(f"Unexpected PDFium header digest for {name}")


if __name__ == "__main__":
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name in HEADERS:
        url = f"https://raw.githubusercontent.com/chromium/pdfium/{COMMIT}/public/{name}"
        with urlopen(url, timeout=30) as response:
            data = response.read()
        check(name, data)
        (DIRECTORY / name).write_bytes(data)
