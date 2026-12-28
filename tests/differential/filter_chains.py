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


def main():
    payloads = [b"", b"\xff", bytes(range(256)), bytes(4096), random.Random(741).randbytes(519)]
    cases = [
        trial(filters, raw)
        for count in range(6)
        for filters in itertools.product(["/ASCII85Decode", "/FlateDecode"], repeat=count)
        for raw in payloads
    ]
    CORPUS.parent.mkdir(parents=True, exist_ok=True)
    CORPUS.write_text(json.dumps(cases), encoding="ascii")
    print(f"Filter chains seed=741 cases={len(cases)}", flush=True)
    subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "--tag", "assurance",
         "-k", "filter chain Python round trips"],
        cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
    )


if __name__ == "__main__":
    main()
