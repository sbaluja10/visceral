// Runs in a dedicated worker. Only Blood's output is displayed in Explore and Replay.
let api;

// ISO 32000-1 §7.2.2 Tables 1 and 2, independent of the Blood predicates.
// This table is only a cross-check and a local performance baseline.
const reference = new Uint8Array(256).fill(3);
for (const b of [0, 9, 10, 12, 13, 32]) reference[b] = 1;
for (const b of [40, 41, 60, 62, 91, 93, 123, 125, 47, 37]) reference[b] = 2;

function checkEqual(a, b) {
  if (!a.length || a.length !== b.length) throw new Error("Incomplete classification buffers.");
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) throw new Error("Class mismatch at byte " + i);
  }
}

function run(bytes, racing) {
  if (!bytes.length) throw new Error("Provide at least one byte.");
  // Repeat whole small inputs outside the timer to reduce clock noise.
  const copies = racing ? Math.ceil(262144 / bytes.length) : 1;
  const n = bytes.length * copies;
  const size = n * (racing ? 3 : 2);
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw new Error("Couldn't allocate WebAssembly memory.");
  try {
    const input = new Uint8Array(api.memory.buffer, p, n);
    input.set(bytes);
    for (let start = bytes.length; start < n; start *= 2) {
      input.copyWithin(start, 0, Math.min(start, n - start));
    }
    function blood() {
      if (api.classify(p, n, p + n, n) !== n) throw new Error("Incomplete Blood output.");
    }
    blood();
    const classes = new Uint8Array(api.memory.buffer, p + n, n);
    if (!racing) return classes.slice();

    const comparison = new Uint8Array(api.memory.buffer, p + 2 * n, n);
    function javascript() {
      for (let i = 0; i < n; i++) comparison[i] = reference[input[i]];
    }
    javascript();
    checkEqual(classes, comparison);
    const rates = [[], []];
    const engines = [blood, javascript];
    for (let round = 0; round < 9; round++) {
      for (const index of [round % 2, 1 - round % 2]) {
        const classify = engines[index];
        const begin = performance.now();
        let elapsed, iterations = 0;
        do {
          classify();
          iterations++;
          elapsed = performance.now() - begin;
        } while (elapsed < 12 && iterations < 4096);
        if (elapsed <= 0) throw new Error("The browser timer is unavailable.");
        rates[index].push(n * iterations / elapsed / 1000);
      }
      checkEqual(classes, comparison);
    }
    return { copies, size: n, median: rates.map(values => values.sort((a, b) => a - b)[4]) };
  } finally {
    api.blood_free(p, size);
  }
}

self.onmessage = ({ data }) => {
  const { id, action, bytes } = data;
  try {
    if (action === "init") {
      const module = new WebAssembly.Module(data.wasm);
      api = new WebAssembly.Instance(module).exports;
      api.__wasm_call_ctors?.();
      checkEqual(run(Uint8Array.from({ length: 256 }, (_, i) => i), false), reference);
      self.postMessage({ action });
    } else if (action === "race") {
      self.postMessage({ action, id, result: run(bytes, true) });
    } else {
      const result = run(bytes, false);
      self.postMessage({ action, id, result }, [result.buffer]);
    }
  } catch (error) {
    self.postMessage({ action, id, error: error.message });
  }
};
