"""Compare the byte tests' actual input tables against the published PDF 1.7 tables."""

import argparse
import hashlib
import io
import json
import logging
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/PDF32000_2008.pdf"
SHA256 = "9de0ca9e8570d6209e8bd48a355be8eb6ec376acfc3fc3ae97cd8730351417ff"
# Shared reference for the independent Python-only and Blood CI jobs.
TABLES = ([0, 9, 10, 12, 13, 32], [40, 41, 60, 62, 91, 93, 123, 125, 47, 37])


def standard():
    from pypdf import PdfReader

    # Cache the standard outside published artifacts. Check even a local copy.
    path = ROOT / ".reports/standards/PDF32000_2008.pdf"
    if path.is_file():
        data = path.read_bytes()
    else:
        data = subprocess.check_output(["curl", "-fsSL", "--retry", "3", "--max-time", "90", URL])
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Review the PDF 1.7 source before changing its digest")
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return PdfReader(io.BytesIO(data))


def published_tables(pdf):
    # Printed pages 12–13. Cross-check decimal, hex and the delimiter glyph.
    white = re.findall(r"^(\d+) ([\dA-F]{2}) \d+ ", pdf.pages[19].extract_text(), re.M)
    delim = re.findall(r"^(\S) (\d+) ([\dA-F]{2}) \d+ ", pdf.pages[20].extract_text(), re.M)
    w = [int(d) for d, h in white if int(d) == int(h, 16)]
    p = [int(d) for c, d, h in delim if ord(c) == int(d) == int(h, 16)]
    if len(white) != 6 or len(delim) != 10 or len(set(w + p)) != 16:
        raise ValueError("Incomplete or inconsistent ISO tables")
    return w, p


def blood(engine, *args):
    proc = subprocess.run(
        ["blood", "--frozen", "--json", "test", "--engine", engine, *args],
        cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, stdout=subprocess.PIPE, text=True,
    )
    if proc.returncode:
        print(proc.stdout)
        proc.check_returncode()
    result = json.loads(proc.stdout)
    if result["refused"] or result["skipped"] or result["cached"] or result["executed"] != result["passed"]:
        raise ValueError(f"Incomplete {engine} byte tests")
    return result


def classifiers():
    export = blood("native", "--tag", "assurance", "-k", "export classification tables", "--show-output")
    row, = export["choices"]
    output = row["observation"]["stderr"]
    for i, values in enumerate(TABLES, 1):
        actual = [int(s) for s in re.findall(rf"^TABLE {i} (\d+)$", output, re.M)]
        if sorted(actual) != sorted(values):
            raise ValueError(f"Table {i} expects {values}, found {actual}")
    for engine in ("native", "vm"):
        checks = blood(engine, "-k", "§7.2.2")
        if checks["passed"] != 3:
            raise ValueError(f"Review the {engine} byte test inventory")
        print(f"ISO 32000-1 §7.2.2 tables 1–2 matched all 256 inputs on {engine}")


if __name__ == "__main__":
    import macroman
    import symbolic
    import winansi

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("standard", "classifiers"))
    if parser.parse_args().check == "standard":
        logging.getLogger("pypdf").setLevel(logging.ERROR)  # Optional CFF glyph warnings.
        pdf = standard()
        winansi.published(pdf)
        macroman.published(pdf)
        symbolic.published(pdf)
        actual = published_tables(pdf)
        if actual != TABLES:
            raise ValueError(f"Published ISO tables differ from reviewed data. Extracted {actual}")
        print("ISO 32000-1 §7.2.2 tables 1–2 matched the published standard")
    else:
        classifiers()
        winansi.check_blood(blood)
        macroman.check_blood(blood)
        symbolic.check_blood(blood)
