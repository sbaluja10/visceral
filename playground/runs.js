// This local lesson takes only the ASCII stream. All offsets, byte codes,
// run and font IDs and mapped scalars come back from Blood.
$("textRuns").ontoggle = () => {
  const buttons = $("runPieces"), result = $("runText");
  if (!$("textRuns").open || buttons.childElementCount) return;
  const bytes = decode(samples.simpleRuns);
  const source = new TextDecoder("ascii").decode(bytes);
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const size = 192 + bytes.length;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the text example.");
    try {
      new Uint8Array(api.memory.buffer, p + 192, bytes.length).set(bytes);
      const count = api.sample_runs(p + 192, bytes.length, p, 48);
      if (!count || count > 6) throw Error("Could not assemble the text example.");
      const rows = new Uint32Array(api.memory.buffer, p, 8 * count).slice();
      for (let i = 0; i < rows.length; i += 8) {
        const [start, end, run, font, byte, n] = rows.subarray(i);
        const value = String.fromCodePoint(...rows.subarray(i + 6, i + 6 + n));
        const label = byte === 256 ? "Adjustment" : byte === 257 ? "Empty" : value === " " ? "Space" : value;
        const button = element("button", "quiet", label);
        button.onclick = () => {
          for (const b of buttons.children) b.setAttribute("aria-pressed", b === button);
          $("runSource").replaceChildren(source.slice(0, start), element("mark", "", source.slice(start, end)),
                                        source.slice(end));
          const code = byte < 256 ? "Code " + hexByte(byte) : label;
          $("runDetail").textContent = "Run " + (run + 1) + " · Font " + font + " · " + code +
            " · Bytes [" + start + ", " + end + ")";
        };
        buttons.append(button);
        result.textContent += value;
      }
      buttons.firstChild.click();
    } finally {
      api.blood_free(p, size);
    }
  } catch (error) {
    result.textContent = error.message;
  }
};
