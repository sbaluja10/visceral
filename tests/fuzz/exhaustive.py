"""Compare every one-byte replacement and output budget against Python zlib."""

import os
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / ".reports/assurance/flate-results.bin"
ERRORS = {b"L": "OutputTooLarge", b"E": "stream error"}


def stream(name):
    # These synthetic PDFs each contain one LF-delimited stream.
    _, body = (ROOT / "fixtures/synthetic" / name).read_bytes().split(b"\nstream\n")
    data, _ = body.split(b"\nendstream\n")
    return data


def expected_results(decoded, limit):
    if decoded is None:
        # The output limit can be reached before the stream error.
        return ("OutputTooLarge", "stream error")
    return ("OutputTooLarge",) if limit < len(decoded) else (decoded,)


def compare(rows):
    encoded = stream("hello-flate.pdf")
    plain = stream("hello.pdf")
    if len(encoded) != 52 or len(plain) != 44 or zlib.decompress(encoded) != plain:
        raise SystemExit("Unexpected Flate fixture")

    valid = accepted = capped = invalid = caught = 0
    for i in range(52):
        for value in range(256):
            trial = encoded[:i] + bytes([value]) + encoded[i + 1:]
            if rows.read(52) != trial:
                raise SystemExit(f"Missing or wrong Flate input at {i=} {value=}")
            try:
                decoded = zlib.decompress(trial)
            except zlib.error:
                decoded = None
            else:
                if decoded != plain:
                    raise SystemExit(f"Unexpected zlib output at {i=} {value=}")
                valid += 1

            for limit in range(65):
                status = rows.read(1)
                result = rows.read(44) if status == b"D" else ERRORS.get(status)
                expected = expected_results(decoded, limit)
                if result not in expected:
                    raise SystemExit(f"Flate mismatch at {i=} {value=} {limit=} {expected=} {result=}")
                if decoded is None:
                    invalid += 1
                elif status == b"L":
                    capped += 1
                else:
                    accepted += 1
                    # Reuse the native decode as a +1 budget fault for the preceding request.
                    if result not in expected_results(decoded, limit - 1):
                        caught += 1

    cases = accepted + capped + invalid
    counts = f"{cases=} {valid=} {accepted=} {capped=} {invalid=} plus_one_caught={caught}"
    if rows.read(1) or (cases, valid, accepted, capped, invalid, caught) != (
        865280, 118, 2478, 5192, 857610, 118
    ):
        raise SystemExit(f"Unexpected Flate coverage or trailing data. {counts}")
    print(f"FlateDecode exhaustive {counts}")


if __name__ == "__main__":
    RESULTS.unlink(missing_ok=True)
    subprocess.run(
        ["blood", "--frozen", "test", "--engine", "native", "--tag", "assurance",
         "-k", "FlateDecode exhaustive replacements"],
        cwd=ROOT, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
    )
    with RESULTS.open("rb") as rows:
        compare(rows)
