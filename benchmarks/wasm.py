"""Gate full release playground Wasm against a known fast build on this runner."""

import argparse
import base64
import hashlib
import math
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from statistics import median

from benchmarks.compare import ROOT, environment, report, revision, run, snapshot

# Mainline squash of 63cff0d. Do not follow a moving (possibly slow) PR base.
CONTROL = "fa1fb55f22439f7a34ee5dff6b9a12f7eb094924"
REPORT = ROOT / ".benchmarks" / "wasm.json"
PAIRS = 12
WARMUP_MS = 80
SAMPLE_MS = 25
MIB = 1 << 20
HELLO = "BT\n/F1 18 Tf\n72 720 Td\n(Hello, Blood!) Tj\nET"


def classify(name, pattern, n):
    return dict(name="classify/" + name, stage="classify", pattern=pattern, n=n)


def tokenize(name, pattern, repeats, copies=1):
    width = len(pattern.encode("ascii")) * repeats
    return dict(name="tokenize/" + name, stage="tokenize", pattern=pattern, width=width, n=width * copies)


CASES = [
    classify("small", "all", 4096 + 1),
    classify("aligned", "all", 65536),
    classify("all", "all", MIB + 13),
    classify("syntax", "<< /Key [(abc) 0 -1.5] >> % comment\r\n", MIB + 13),
    classify("binary", "binary", MIB + 13),
    classify("large", "binary", 4 * MIB + 15),
    tokenize("hello", HELLO, 1, copies=512),
    tokenize("paths", "q\n12 345 m 678 9 l S\nQ\n", 4096),
    tokenize("text", "BT/F2 12 Tf 10 20 Td (" + "plain text " * 64 + ")Tj ET\r\n", 1024),
]


def summarize(samples, n):
    if len(samples) != PAIRS:
        raise ValueError(f"Expected {PAIRS} samples per side")
    times = []
    for sample in samples:
        calls, elapsed = sample["calls"], sample["elapsed"]
        if (type(calls) is not int or calls <= 0 or not math.isfinite(elapsed)
                or elapsed < SAMPLE_MS):
            raise ValueError(f"Invalid sample {sample}")
        times.append(elapsed / calls)
    return dict(ms=times, median_ms=median(times), p95_ms=sorted(times)[math.ceil(.95 * PAIRS) - 1],
                mb_per_sec=n / median(times) / 1000)


def compare(rows):
    if not rows or [(r["name"], r["n"]) for r in rows] != [(c["name"], c["n"]) for c in CASES]:
        raise ValueError("Missing, duplicate, reordered or changed Wasm workloads")
    results = []
    for row in rows:
        base, candidate = (summarize(row[key], row["n"]) for key in ("base", "candidate"))
        ratios = [new / old for old, new in zip(base["ms"], candidate["ms"], strict=True)]
        ratio = median(ratios)
        slow_pairs = sum(r >= 1.5 for r in ratios)
        status = "investigate" if ratio >= 1.10 else "repeat" if ratio > 1.05 else "ok"
        if ratio >= 2 and slow_pairs >= 9:
            status = "regression"
        results.append(dict(name=row["name"], base=base, candidate=candidate, ratios=ratios,
                            median_ratio=ratio, slow_pairs=slow_pairs, status=status))
    return results


def build(browser, root, info):
    subprocess.run([sys.executable, "playground/build.py"], cwd=root, check=True)
    page = browser.new_page(offline=True)
    page.goto((root / "build/playground/index.html").as_uri())
    encoded = page.evaluate("wasm")
    module = base64.b64decode(encoded, validate=True)
    info.update(bytes=len(module), sha256=hashlib.sha256(module).hexdigest())
    return page, encoded


def measure(ref, data):
    from playwright.sync_api import sync_playwright

    rev = revision(ref or "HEAD")
    dirty = ref is None and bool(run(ROOT, "git", "status", "--porcelain"))
    data.update(base={"revision": CONTROL}, candidate={"revision": rev, "dirty": dirty},
                cases=CASES, pairs=PAIRS, warmup_ms=WARMUP_MS, sample_ms=SAMPLE_MS, **environment())
    with sync_playwright() as tools:
        browser = tools.chromium.launch(channel=os.environ.get("PLAYGROUND_BROWSER", "chrome"))
        data["chromium"] = browser.version
        with snapshot(rev) if ref else nullcontext(ROOT) as root:
            page, candidate = build(browser, root, data["candidate"])
            page.close()
        with snapshot(CONTROL) as root:
            page, _ = build(browser, root, data["base"])
            return page.evaluate("""async ([driver, config]) => {
              const worker = spawnWorker(driver);
              let timer;
              try {
                return await new Promise((resolve, reject) => {
                  timer = setTimeout(() => reject(Error("Wasm worker timed out")), 120000);
                  worker.onerror = e => reject(Error(e.message));
                  worker.onmessage = e => resolve(e.data);
                  worker.postMessage({...config, base: decode(wasm), candidate: decode(config.candidate)});
                });
              } finally {
                clearTimeout(timer);
                worker.terminate();
              }
            }""", [Path(__file__).with_name("worker.js").read_text(),
                   dict(candidate=candidate, cases=CASES, pairs=PAIRS, warmup=WARMUP_MS, duration=SAMPLE_MS)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", help="Trusted local Git revision (default: working tree)")
    args = parser.parse_args()
    with report(REPORT) as data:
        data["samples"] = measure(args.candidate, data)
        data["results"] = results = compare(data["samples"])
        for row in results:
            prefix = {"regression": "::error::", "investigate": "::warning::"}.get(row["status"], "")
            print(f"{prefix}{row['name']:20} {row['base']['median_ms']:.5f} -> {row['candidate']['median_ms']:.5f} ms "
                  f"{row['median_ratio']:.2f}x  {row['slow_pairs']}/{PAIRS} pairs >=1.5x"
                  f"  {row['status']}")
        return int(any(row["status"] == "regression" for row in results))


if __name__ == "__main__":
    sys.exit(main())
