// The example is independent of the greeting and of user-selected files.
// Keep only its input and let Blood select the span and every scalar.
(() => {
  const mode = $("cmapMode");
  const decoder = new TextDecoder();
  const field = $("cmapCode"), result = $("cmapResult"), source = $("cmapData");
  let reader;
  function lookupCode() {
    const [sample, policy] = {
      original: ["tounicode", 0], strict: ["emptyBlocks", 0], allow: ["emptyBlocks", 1],
      bmpStrict: ["bmp", 0], bmp: ["bmp", 2], inline: ["inline", 3], bare: ["bare", 3],
      capacityStrict: ["capacity", 0], capacity: ["capacity", 5],
      pairStrict: ["emptyPair", 0], pairBlocks: ["emptyPair", 1], pair: ["emptyPair", 8],
      carryStrict: ["carry", 0], carry: ["carry", 7],
      wrapperStrict: ["legacyWrapper", 0], wrapper: ["legacyWrapper", 6],
      pathStrict: ["fontPath", 0], path: ["fontPath", 4],
    }[mode.value];
    const input = decode(samples[sample]);
    source.textContent = decoder.decode(input);
    source.scrollTop = 0;
    const hex = field.value.trim();
    if (!/^(?:[a-fA-F0-9]{2}){1,4}$/.test(hex)) {
      result.textContent = "Enter one to four bytes in hex.";
      return;
    }
    const code = Uint8Array.from(hex.match(/../g), pair => parseInt(pair, 16));
    // Two offsets and at most 256 scalars. Keep the u32 view aligned.
    const words = 258, size = words * 4 + input.length + code.length;
    const p = reader.blood_alloc(size, 16) >>> 0;
    if (!p) throw new Error("Allocation failed.");
    try {
      const data = p + words * 4;
      new Uint8Array(reader.memory.buffer, data, input.length).set(input);
      new Uint8Array(reader.memory.buffer, data + input.length, code.length).set(code);
      const n = reader.tounicode(data, input.length, data + input.length, code.length, p, words, policy);
      if (n < 3) {
        result.textContent = ["CMap rejected", "Outside codespace", "Unmapped"][n];
        return;
      }
      // Parsing can grow memory. Obtain the result view after the call.
      const [start, end, ...values] = new Uint32Array(reader.memory.buffer, p, n);
      if (start >= end || end > input.length) throw new Error("Invalid source range.");
      const mark = document.createElement("mark");
      mark.textContent = decoder.decode(input.subarray(start, end));
      source.replaceChildren(decoder.decode(input.subarray(0, start)), mark, decoder.decode(input.subarray(end)));
      source.scrollTop = Math.max(0, mark.offsetTop - source.offsetTop - source.clientHeight / 2);
      const points = values.map(u => "U+" + u.toString(16).toUpperCase().padStart(4, "0"));
      result.textContent = String.fromCodePoint(...values) + " · " + points.join(" ") + " · bytes [" + start + ", " + end + ")";
    } finally {
      reader.blood_free(p, size);
    }
  }
  function updateLookup() {
    try {
      if (!reader) {
        reader = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
        reader.__wasm_call_ctors?.();
      }
      lookupCode();
    } catch {
      result.textContent = "Could not read the sample.";
    }
  }
  $("cmap").addEventListener("toggle", () => { if ($("cmap").open) updateLookup(); });
  mode.addEventListener("change", updateLookup);
  field.addEventListener("input", updateLookup);
})();
