"""Fetch only public, hash-pinned inputs. Never unpack archive paths to disk."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile
import zlib

PANEL = Path(__file__).with_name("panel.csv")
TEX = ("https://archive.ubuntu.com/ubuntu/pool/universe/t/texlive-extra/"
       "texlive-humanities-doc_2023.20240207-1_all.deb")
TEX_SHA = "c2a9aec7890e4414c7a0bc88119281fc92e3910e48cf7099fac37e20ab3eebdb"
DOCLAY = ("https://codait-cos-dax.s3.us.cloud-object-storage.appdomain.cloud/"
          "dax-doclaynet/1.0.0/DocLayNet_extra.zip")
MAX_PDF = 2 << 20


def panel():
    with PANEL.open() as f:
        rows = list(csv.DictReader(f))
    if (Counter(r["corpus"] for r in rows) != {"tex": 64, "doclay": 64}
            or len({r["sha256"] for r in rows}) != len(rows)):
        raise ValueError("unexpected panel membership")
    for r in rows:
        if len(r["sha256"]) != 64 or bytes.fromhex(r["sha256"]).hex() != r["sha256"]:
            raise ValueError("invalid panel digest")
    return rows


def download(url, size, *options):
    return subprocess.check_output([
        "curl", "-fsSL", "--retry", "2", "--max-time", "60", "--max-filesize", str(size),
        *options, url,
    ])


def tex_files(wanted):
    archive = download(TEX, 33056632)
    if sha256(archive).hexdigest() != TEX_SHA:
        raise ValueError("TeX Live package digest mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        deb = Path(tmp) / "docs.deb"
        deb.write_bytes(archive)
        with subprocess.Popen(["dpkg-deb", "--fsys-tarfile", deb], stdout=subprocess.PIPE) as p:
            with tarfile.open(fileobj=p.stdout, mode="r|") as tar:
                for item in tar:
                    if item.isfile() and item.name.endswith(".pdf") and item.size <= MAX_PDF:
                        data = tar.extractfile(item).read()
                        key = sha256(data).hexdigest()
                        if key in wanted:
                            yield key, data
            # Drain any tar padding before checking the producer.
            p.stdout.read()
            if p.wait():
                raise RuntimeError("could not read TeX Live documentation")


def doclay_files(rows):
    # Three contiguous windows in an 8 GB ZIP. The archive uses raw deflate
    # and data descriptors, so sizes in the local headers are not authoritative.
    for start in (404004334, 709818445, 873182473):
        size = 12 << 20
        window = download(DOCLAY, size, "--range", f"{start}-{start + size - 1}",
                          "-H", 'If-Match: "56a63e0408a7076bceaac038ab9842ca-120"')
        if len(window) != size:
            raise ValueError("incomplete DocLayNet range")
        for row in rows:
            at = int(row["offset"]) - start
            if not 0 <= at < size:
                continue
            signature, method, name, extra = struct.unpack_from("<4s4xH16xHH", window, at)
            if signature != b"PK\x03\x04" or method != 8:
                raise ValueError("unexpected DocLayNet ZIP header")
            data = memoryview(window)[at + 30 + name + extra:]
            decoder = zlib.decompressobj(-15)
            pdf = decoder.decompress(data[:MAX_PDF + 4096], MAX_PDF + 1)
            if not decoder.eof or len(pdf) > MAX_PDF or sha256(pdf).hexdigest() != row["sha256"]:
                raise ValueError("DocLayNet member mismatch")
            yield row["sha256"], pdf


def prepare(directory):
    rows = panel()
    directory.mkdir(parents=True, exist_ok=True)
    missing = [r for r in rows if not (directory / (r["sha256"] + ".pdf")).exists()]
    tex = {r["sha256"] for r in missing if r["corpus"] == "tex"}
    doclay = [r for r in missing if r["corpus"] == "doclay"]
    for batch in (tex_files(tex) if tex else (), doclay_files(doclay) if doclay else ()):
        for key, data in batch:
            (directory / (key + ".pdf")).write_bytes(data)
    return rows


def read(directory, row):
    path = directory / (row["sha256"] + ".pdf")
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_PDF:
        raise ValueError("missing or invalid panel file")
    data = path.read_bytes()
    if sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("panel digest mismatch")
    return data
