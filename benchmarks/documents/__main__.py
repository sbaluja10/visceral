"""Check native whole-document adapters. Opt into timing only on a quiet machine."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import zlib

from .runner import Adapter, PACKAGES, build_worker, environment, execute, reference_adapter, visceral_adapter
from .workloads import STAGES, workloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", action="store_true", help="10 warmups, 100 samples per row")
    parser.add_argument("--require", nargs="+", choices=[*PACKAGES, "visceral"], default=[],
                        help="fail if a named adapter is unavailable")
    parser.add_argument("--visceral", type=Path, help="trusted native v1 adapter shared library")
    parser.add_argument("--visceral-build", help="Blood version, revision and build options")
    args = parser.parse_args()
    if bool(args.visceral) != bool(args.visceral_build):
        parser.error("supply both --visceral and --visceral-build")
    if (sys.platform, platform.machine()) not in {("darwin", "arm64"), ("linux", "x86_64")}:
        parser.error("supported targets are macOS arm64 and Linux x86_64")
    samples, warmups = (100, 10) if args.measure else (0, 0)
    cases = workloads()
    report = {
        "schema": 1, "environment": environment(), "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "mode": "warm" if samples else "smoke", "warmups": warmups, "samples": samples,
        "protocol": "One untimed check per process, fresh document on each call, warm library and RAM. "
                    "CLOCK_MONOTONIC_RAW includes output and document disposal. "
                    "Peak RSS includes setup and buffers. Allocation counts unavailable.",
        "inputs": {}, "engines": {}, "results": [],
    }
    for case in cases:
        lines = sum(len(p.lines) for p in case.pages)
        report["inputs"][case.name] = {
            "sha256": sha256(case.data).hexdigest(), "bytes": len(case.data),
            "pages": len(case.pages), "operations": lines * 5, "objects": lines,
        }

    with TemporaryDirectory(prefix="documents-") as tmp:
        directory = Path(tmp)
        worker = build_worker(directory)
        available = set()
        for name in (*PACKAGES, "visceral"):
            try:
                if name != "visceral":
                    adapter = reference_adapter(directory, name)
                elif args.visceral:
                    adapter = Adapter(name, args.visceral.resolve(strict=True), None,
                                      {"build": args.visceral_build})
                else:
                    adapter = visceral_adapter(directory)
            except FileNotFoundError as error:
                if name == "visceral" and not args.visceral:
                    raise  # The bundled parser and compiler are required.
                report["engines"][name] = {"status": "unavailable", "reason": str(error)}
                continue
            available.add(name)
            report["engines"][name] = {
                "status": "available", **adapter.metadata,
                "adapter_sha256": sha256(adapter.path.read_bytes()).hexdigest(),
            }
            for case in cases:
                for stage in STAGES:
                    row = execute(worker, adapter, case, stage, warmups, samples)
                    report["results"].append({"engine": name, "input": case.name, "stage": stage, **row})
    print(json.dumps(report, indent=2))
    if set(args.require) - available or "visceral" not in available:
        raise SystemExit("Missing native adapter. See engines in report and benchmarks/documents/README.md")


if __name__ == "__main__":
    main()
