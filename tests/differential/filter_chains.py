"""Encode independent binary payloads for every order of up to five filters."""

import base64
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import zlib

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / ".reports/assurance/filter_chains.json"


def trial(filters, raw):
    encoded = raw
    intermediate = 0
    for i, name in enumerate(reversed(filters)):
        if i:
            intermediate = max(intermediate, len(encoded))
        if name == "/ASCII85Decode":
            encoded = base64.a85encode(encoded) + b"~>"
        else:
            encoded = zlib.compress(encoded)
    return {
        "dictionary": "<< /Filter [" + " ".join(filters) + "] >>",
        "count": len(filters),
        "intermediate": intermediate,
        "encoded": list(encoded),
        "raw": list(raw),
    }


def png_trials():
    """Encode from original neighboring bytes, including sub-byte and 16-bit samples."""
    rng = random.Random(7444)
    for predictor, colors, bits, columns in itertools.product(
        range(10, 16), (1, 2, 3, 5, 17), (1, 2, 4, 8, 16), (1, 3, 17)
    ):
        width = (columns * colors * bits + 7) // 8
        stride = (colors * bits + 7) // 8
        tags = rng.sample(range(5), 5)
        raw = rng.randbytes(width * len(tags))
        encoded = bytearray()
        above = bytes(width)
        for y, tag in enumerate(tags):
            row = raw[y * width:(y + 1) * width]
            encoded.append(tag)
            for x, byte in enumerate(row):
                left = row[x - stride] if x >= stride else 0
                up = above[x]
                corner = above[x - stride] if x >= stride else 0
                target = left + up - corner
                paeth = min((left, up, corner), key=lambda n: abs(n - target))
                encoded.append((byte - (0, left, up, (left + up) // 2, paeth)[tag]) % 256)
            above = row
        member = zlib.compress(encoded)
        yield {
            "dictionary": (f"<</Filter [/ASCII85Decode /FlateDecode] /DecodeParms [null "
                           f"<</Predictor {predictor} /Colors {colors} /BitsPerComponent {bits} "
                           f"/Columns {columns}>>]>>"),
            "count": 2,
            "intermediate": len(member),
            "encoded": list(base64.a85encode(member) + b"~>"),
            "raw": list(raw),
        }


def main():
    payloads = [b"", b"\xff", bytes(range(256)), bytes(4096), random.Random(741).randbytes(519)]
    cases = [
        trial(filters, raw)
        for count in range(6)
        for filters in itertools.product(["/ASCII85Decode", "/FlateDecode"], repeat=count)
        for raw in payloads
    ]
    cases.extend(png_trials())
    CORPUS.parent.mkdir(parents=True, exist_ok=True)
    CORPUS.write_text(json.dumps(cases), encoding="ascii")
    print(f"Filter chains seeds=741,7444 cases={len(cases)}", flush=True)
    subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "--tag", "assurance",
         "-k", "filter chain Python round trips"],
        cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
    )


if __name__ == "__main__":
    main()
