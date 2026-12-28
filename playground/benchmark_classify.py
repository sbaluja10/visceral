"""Check the release classifier in an offline playground, optionally timing it."""

from math import ceil
import os
from pathlib import Path
from statistics import median
import sys

from playwright.sync_api import sync_playwright

from build import OUTPUT


# Run in the page's engine worker so the oracle is the existing JS classifier.
DRIVER = """
self.onmessage = ({data}) => {
  load(data.wasm);
  const results = [];
  function check(bytes, name) {
    const n = bytes.length;
    const expected = new Uint8Array(n);
    classifyJS(bytes, expected);
    const size = 2 * n + 16;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Allocation failed");
    const input = new Uint8Array(api.memory.buffer, p, n);
    const output = new Uint8Array(api.memory.buffer, p + n, n);
    const guard = new Uint8Array(api.memory.buffer, p + 2 * n, 16);
    input.set(bytes);
    guard.fill(255);
    output.fill(0);
    if (api.classify(p, n, p + n, n - 1) !== 0 || output.some(b => b !== 0))
      throw Error("Short output accepted or modified at length " + n);

    function batch(copies) {
      output.fill(0);
      let count = 0;
      const start = performance.now();
      for (let i = 0; i < copies; i++) count += api.classify(p, n, p + n, n);
      const elapsed = performance.now() - start;
      if (count !== n * copies || guard.some(b => b !== 255)) throw Error("Count or guard at " + n);
      checkEqual(input, bytes);
      checkEqual(output, expected);
      return elapsed / copies;
    }
    batch(1);
    const ms = [];
    if (name && data.samples) {
      batch(16);
      for (let i = 0; i < data.samples; i++) ms.push(batch(8));
    }
    results.push({name, n, ms});
    api.blood_free(p, size);
  }

  const bytes = new Uint8Array((1 << 20) + 13);
  for (let i = 0; i < bytes.length; i++) bytes[i] = i;
  for (const n of [1, 15, 16, 17]) check(bytes.subarray(0, n));
  for (let tail = 0; tail < 16; tail++) check(bytes.subarray(0, 65536 + tail));
  check(bytes, "all bytes");
  const syntax = new TextEncoder().encode("<< /Key [(abc) 0 -1.5] >> % comment\\r\\n");
  for (let i = 0; i < bytes.length; i++) bytes[i] = syntax[i % syntax.length];
  check(bytes, "syntax");
  // Fixed-seed LCG. Use the high byte to avoid the short cycle of the low bits.
  let state = 42;
  for (let i = 0; i < bytes.length; i++) {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    bytes[i] = state >>> 24;
  }
  check(bytes, "binary");
  self.postMessage(results);
};
"""


def check_classification(page, samples=0):
    return page.evaluate("""async ([driver, samples]) => {
      const worker = spawnWorker(driver);
      let timer;
      try {
        return await new Promise((resolve, reject) => {
          timer = setTimeout(() => reject(new Error("Classifier worker timed out")), 60000);
          worker.onerror = e => reject(new Error(e.message));
          worker.onmessage = e => resolve(e.data);
          worker.postMessage({wasm: decode(wasm), samples});
        });
      } finally {
        clearTimeout(timer);
        worker.terminate();
      }
    }""", [DRIVER, samples])


if __name__ == "__main__":
    with sync_playwright() as tools:
        browser = tools.chromium.launch(channel=os.environ.get("PLAYGROUND_BROWSER", "chrome"))
        print(f"Chromium {browser.version}, 21 samples of 8 calls")
        for path in sys.argv[1:] or [OUTPUT]:
            page = browser.new_page(offline=True)
            page.goto(Path(path).resolve().as_uri())
            for row in check_classification(page, samples=21):
                if not row["ms"]:
                    continue
                ms = median(row["ms"])
                p95 = sorted(row["ms"])[ceil(0.95 * len(row["ms"])) - 1]
                print(f"{path} {row['name']} {row['n']} bytes  median {ms:.4f} ms  "
                      f"p95 {p95:.4f} ms  {row['n'] / ms / 1000:.1f} MB/s")
            page.close()
        browser.close()
