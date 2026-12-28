"""Reconstruct the 11,597 public PDFs. Only verified SHA-256 names reach disk."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import zipfile

from tests.text_corpus.inputs import DOCLAY

PACKAGES = Path(__file__).with_name("packages.json")
MAX_PDF = 64 << 20
MEMBERSHIP = "c04597ca8b8fd077251a748e57cdf5fabf36ce4e70571cf97c57ca293d0b4130"
ZIP_SIZE = 8_008_878_198
ETAG = '"56a63e0408a7076bceaac038ab9842ca-120"'
CURL = ["curl", "-q", "-fsSL", "--retry", "3", "--max-time", "600"]


def tex_files(tmp):
    target = tmp / "documentation.deb"
    for package in json.loads(PACKAGES.read_text()):
        size = int(package["Size"])
        url = "https://archive.ubuntu.com/ubuntu/" + package["Filename"]
        subprocess.run([*CURL, "--max-filesize", str(size), "-o", target, url], check=True)
        with target.open("rb") as f:
            if target.stat().st_size != size or file_digest(f, "sha256").hexdigest() != package["SHA256"]:
                raise ValueError(f"Unexpected package: {url}")
        with subprocess.Popen(["dpkg-deb", "--fsys-tarfile", target], stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
                for item in archive:
                    if item.isfile() and item.name.lower().endswith(".pdf"):
                        if not 0 < item.size <= MAX_PDF:
                            raise ValueError("Unexpected TeX PDF size")
                        yield archive.extractfile(item).read()
            proc.stdout.read()
            if proc.wait():
                raise RuntimeError("Could not read pinned TeX package")


def fetch_range(stream, start, end):
    size = end - start
    if not 0 < size <= 128 << 20 or start < 0 or end > ZIP_SIZE:
        raise ValueError("Invalid archive range")
    data = subprocess.check_output([*CURL, "--range", f"{start}-{end - 1}",
                                    "-H", f"If-Match: {ETAG}", "--max-filesize", str(size), DOCLAY])
    if len(data) != size:
        raise ValueError("Incomplete DocLayNet range")
    stream.seek(start)
    stream.write(data)
    stream.flush()


def doclay_files(tmp):
    # The historic sample uses 50 blocks of 100 consecutive PDFs. A sparse
    # file lets zipfile verify local headers and CRCs without an 8 GB transfer.
    with (tmp / "doclay.zip").open("w+b") as stream:
        fetch_range(stream, ZIP_SIZE - (48 << 20), ZIP_SIZE)
        with zipfile.ZipFile(stream) as archive:
            entries = sorted((e for e in archive.infolist() if e.filename.lower().endswith(".pdf")
                              and not e.filename.startswith("__MACOSX/")), key=lambda e: e.header_offset)
            for i in range(50):
                start = i * len(entries) // 50 + 200
                fetch_range(stream, entries[start].header_offset, entries[start + 100].header_offset)
                for entry in entries[start:start + 100]:
                    if not 0 < entry.file_size <= MAX_PDF:
                        raise ValueError("Unexpected DocLayNet PDF size")
                    yield archive.read(entry)


def prepare(directory):
    files = {}
    with TemporaryDirectory() as temp:
        for name, source, expected in (("tex", tex_files, 6597), ("doclay", doclay_files, 5000)):
            before = len(files)
            for data in source(Path(temp)):
                key = sha256(data).hexdigest()
                if key not in files:
                    files[key] = name
                    (directory / key).write_bytes(data)
            if len(files) - before != expected:
                raise ValueError(f"Unexpected {name} document count")
            print(f"Verified {expected} {name} documents", flush=True)
    if sha256("\n".join(sorted(files)).encode()).hexdigest() != MEMBERSHIP:
        raise ValueError("Public corpus membership changed")
    return files
