"""Run the self-tests bundled with the exact verify package that Blood fetched."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = 310  # Review this count with the verify revision in package.lock.


def main():
    subprocess.run(["blood", "--frozen", "pkg", "fetch", "--offline"], cwd=ROOT, check=True)
    info = json.loads(subprocess.check_output(
        ["blood", "--frozen", "--json", "pkg", "info", "verify"], cwd=ROOT
    ))
    if not info["cached"] or info["source"]["path"] != "pkg/verify":
        raise ValueError("The locked verify package is missing or has changed layout")

    # Run outside both the checkout and the read-only package cache.
    with tempfile.TemporaryDirectory(prefix="visceral-verify-") as folder:
        root = Path(shutil.copytree(info["cache_path"], Path(folder) / "verify"))
        result = subprocess.run(
            # One scheduler replay needs the VM. The compiler picks an engine per test.
            ["blood", "--frozen", "--json", "test"], cwd=root,
            stdout=subprocess.PIPE, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, text=True,
        )
        if result.returncode:
            print(result.stdout)
            result.check_returncode()
        stats = json.loads(result.stdout)
        if (stats["executed"] != EXPECTED or stats["passed"] != EXPECTED or
                stats["skipped"] or stats["refused"] or stats["cached"]):
            raise ValueError(f"Review verify self-test coverage. Passed {stats['passed']} of {EXPECTED}")
        print(f"verify at {info['source']['commit']} passed all {EXPECTED} self-tests")


if __name__ == "__main__":
    main()
