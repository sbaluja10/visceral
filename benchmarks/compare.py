"""Compare the working tree with a trusted local revision on this machine."""

import argparse
import io
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(root, *args):
    return subprocess.check_output(args, cwd=root, env={**os.environ, "BLOOD_THREADS": "1"})


def measure(root):
    raw = run(root, "blood", "--frozen", "--json", "bench", "--samples", "30")
    result = json.loads(raw)["benchmarks"]
    if not result:
        raise SystemExit("No benchmarks were measured")
    return result


def compare(base, candidate):
    before = {r["name"]: r for r in base}
    after = {r["name"]: r for r in candidate}
    for name in sorted(before.keys() | after.keys()):
        if name not in before or name not in after:
            print(name, "new" if name in after else "missing")
            continue
        if before[name]["bytes_per_iter"] != after[name]["bytes_per_iter"]:
            print(name, "input size changed, skipping comparison")
            continue
        old, new = before[name]["stats"], after[name]["stats"]
        delta = 100 * (new["median_ns_per_iter"] / old["median_ns_per_iter"] - 1)
        signal = "investigate" if delta > 10 else "repeat" if delta > 5 else ""
        if new["allocs_per_iter"] > old["allocs_per_iter"]:
            signal += " more allocations"
        print(f"{name}  {old['median_ns_per_iter']:.2f} -> {new['median_ns_per_iter']:.2f} ns  "
              f"({delta:+.1f}%)  allocations {old['allocs_per_iter']:.2f} -> {new['allocs_per_iter']:.2f}  {signal}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?", default="HEAD")
    args = parser.parse_args()
    rev = run(ROOT, "git", "rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").decode().strip()
    print(f"Comparing {rev[:12]} with the working tree on one thread", flush=True)
    with tempfile.TemporaryDirectory(prefix="visceral-base-") as folder:
        root = Path(folder)
        with tarfile.open(fileobj=io.BytesIO(run(ROOT, "git", "archive", rev))) as archive:
            archive.extractall(root, filter="data")
        if (root / "package.blood").read_bytes() != (ROOT / "package.blood").read_bytes():
            raise SystemExit("Blood manifests differ. Review the toolchain and dependencies before comparing.")
        run(root, "blood", "pkg", "fetch")
        base = measure(root)
        candidate = measure(ROOT)
    compare(base, candidate)
    report = ROOT / ".benchmarks" / "comparison.json"
    report.parent.mkdir(exist_ok=True)
    report.write_text(json.dumps({
        "revision": rev, "base": base, "working_tree": candidate,
        "head": run(ROOT, "git", "rev-parse", "HEAD").decode().strip(),
        "dirty": bool(run(ROOT, "git", "status", "--porcelain")),
        "compiler": run(ROOT, "blood", "--version").decode().strip(),
    }, indent=2) + "\n")
    print("See .benchmarks/comparison.json for raw results.")


if __name__ == "__main__":
    main()
