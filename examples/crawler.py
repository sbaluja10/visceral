"""Read one PDF from stdin and return a complete page array or a routing error."""

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "build" / "crawler-worker"
MAX_BYTES = 8 << 20


def build(runner):
    WORKER.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORKER.parent) as directory:
        binary = runner.build(ROOT, Path(directory), tagged=True, input_limit=MAX_BYTES,
                              **runner.TAGGED_OPTIONS)
        os.replace(binary, WORKER)


def extract(runner, stream):
    pdf = stream.read(MAX_BYTES + 1)
    if not pdf or len(pdf) > MAX_BYTES:
        return {"error": "empty_input" if not pdf else "input_limit"}
    pages = []
    try:
        result = runner.worker(WORKER, pdf, timeout=30, page_text=pages)
    except OSError:
        return {"error": "worker_unavailable"}
    if result["status"] != "nonempty":
        error = {"error": result["status"]}
        if "reason" in result:
            error["reason"] = result["reason"]
        return error
    return {"pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Compile the native worker and exit")
    args = parser.parse_args()
    # Run as a standalone process with -IS to avoid third-party tests packages.
    sys.path.insert(0, str(ROOT))
    from tests.text_corpus import runner

    if args.build:
        build(runner)
        return 0
    result = extract(runner, sys.stdin.buffer)
    print(json.dumps(result))
    return int("error" in result)


if __name__ == "__main__":
    sys.exit(main())
