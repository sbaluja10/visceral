// Appended to the pinned playground engine in a dedicated worker. Both modules
// see exactly the same bytes and oracle, with no competing race or UI updates.
function workload({stage, pattern, n, width}) {
  const bytes = new Uint8Array(n);
  if (pattern === "binary") {
    let state = 42;
    for (let i = 0; i < n; i++) {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      bytes[i] = state >>> 24;
    }
  } else if (pattern === "all") {
    for (let i = 0; i < n; i++) bytes[i] = i;
  } else {
    const text = new TextEncoder().encode(pattern);
    for (let i = 0; i < n; i++) bytes[i] = text[i % text.length];
  }
  const marks = new Uint8Array(n);
  if (stage === "classify") classifyJS(bytes, marks);
  else if (stage !== "tokenize" || !scanJS(bytes, marks, width)) throw Error("Unsupported stream");
  return {bytes, marks};
}

function scanner(exports, {stage, n, width}, {bytes, marks}) {
  const p = exports.blood_alloc(2 * n, 16) >>> 0;
  if (!p) throw Error("Allocation failed");
  const input = new Uint8Array(exports.memory.buffer, p, n);
  const output = new Uint8Array(exports.memory.buffer, p + n, n);
  input.set(bytes);
  const run = stage === "classify"
    ? () => exports.classify(p, n, p + n, n)
    : () => exports.tokenize(p, n, p + n, n, width);
  // Amortize clock reads on short inputs. Complete every call, including the
  // last one. Only the number of repetitions varies with machine speed.
  const group = Math.ceil(65536 / n);
  return {
    sample(duration) {
      output.fill(0);
      let calls = 0, elapsed;
      const start = performance.now();
      do {
        for (let i = 0; i < group; i++) {
          if (run() !== n) throw Error("Incomplete scan");
        }
        calls += group;
        elapsed = performance.now() - start;
      } while (elapsed < duration);
      checkEqual(input, bytes);
      checkEqual(output, marks);
      return {calls, elapsed};
    },
    free() { exports.blood_free(p, 2 * n); }
  };
}

self.onmessage = ({data}) => {
  const modules = [data.base, data.candidate].map(wasm => {
    load(wasm);
    return api;
  });
  const rows = [];
  for (const spec of data.cases) {
    try {
      const input = workload(spec);
      const lanes = modules.map(mod => scanner(mod, spec, input));
      const samples = [[], []];
      for (const lane of lanes) {
        lane.sample(0);
        lane.sample(data.warmup);
      }
      for (let i = 0; i < data.pairs; i++) {
        for (const side of [i % 2, 1 - i % 2]) {
          samples[side].push(lanes[side].sample(data.duration));
        }
      }
      for (const lane of lanes) lane.free();
      rows.push({name: spec.name, n: spec.n, base: samples[0], candidate: samples[1]});
    } catch (error) {
      throw Error(spec.name + ": " + error.message);
    }
  }
  self.postMessage(rows);
};
