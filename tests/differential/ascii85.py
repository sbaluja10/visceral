"""Feed independent Python Ascii85 encodings to the native Blood decoder."""

import argparse
import base64
import json
import os
import random
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / ".reports/assurance/ascii85.json"
WHITE = b"\0\t\n\f\r "


def payloads(rng):
    yield bytes(range(256))
    for byte in range(256):
        yield bytes([byte])
    for i in range(1024):
        n = rng.randrange(513)
        raw = bytearray(rng.randbytes(n))
        # Exercise the zero abbreviation next to ordinary and partial groups.
        for offset in range(0, n - 3, 4):
            if rng.randrange(8) == 0:
                raw[offset:offset + 4] = bytes(4)
        yield bytes(raw)


def trial(raw, rng):
    # No Adobe opening frame, btoa space shorthand or binary padding.
    encoded = bytearray()
    for digit in base64.a85encode(raw):
        if rng.randrange(7) == 0:
            encoded.append(rng.choice(WHITE))
        encoded.append(digit)
    if base64.a85decode(encoded, ignorechars=WHITE) != raw:
        raise ValueError("Python round trip failed")
    return {"encoded": encoded.decode("ascii") + "~>", "raw": list(raw)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=743)
    seed = parser.parse_args().seed
    rng = random.Random(seed)
    cases = [trial(raw, rng) for raw in payloads(rng)]
    CORPUS.parent.mkdir(parents=True, exist_ok=True)
    CORPUS.write_text(json.dumps(cases), encoding="ascii")
    print(f"ASCII85Decode seed={seed} cases={len(cases)}", flush=True)
    subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "--tag", "assurance",
         "-k", "ASCII85 Python round trips"],
        cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
    )


if __name__ == "__main__":
    main()
