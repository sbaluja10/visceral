"""Read one PDF from stdin and return a complete page array or a routing error."""

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "build" / "crawler-worker"
DOCUMENT_WORKER = ROOT / "build" / "document-worker"
MAX_BYTES = 8 << 20


def build(runner):
    WORKER.parent.mkdir(exist_ok=True)
    # Compile both before replacing either installed worker.
    with TemporaryDirectory(dir=WORKER.parent) as tagged, TemporaryDirectory(dir=WORKER.parent) as document:
        binary = runner.build(ROOT, Path(tagged), tagged=True, input_limit=MAX_BYTES,
                              **runner.TAGGED_OPTIONS)
        reading = runner.build(ROOT, Path(document), tagged=True, input_limit=MAX_BYTES,
                               document_profile=True)
        os.replace(binary, WORKER)
        os.replace(reading, DOCUMENT_WORKER)


def extract(runner, stream, *, document=False):
    pdf = stream.read(MAX_BYTES + 1)
    if not pdf or len(pdf) > MAX_BYTES:
        return {"error": "empty_input" if not pdf else "input_limit"}
    pages = []
    try:
        result = runner.worker(DOCUMENT_WORKER if document else WORKER, pdf, timeout=30, page_text=pages)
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true", help="Compile both native workers and exit")
    mode.add_argument("--document", action="store_true", help="Use document compatibility and infer spacing and reading order")
    args = parser.parse_args()
    # Run as a standalone process with -IS to avoid third-party tests packages.
    sys.path.insert(0, str(ROOT))
    from tests.text_corpus import runner

    if args.build:
        build(runner)
        return 0
    result = extract(runner, sys.stdin.buffer, document=args.document)
    print(json.dumps(result))
    return int("error" in result)


if __name__ == "__main__":
    sys.exit(main())
