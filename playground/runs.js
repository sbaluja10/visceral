// This local lesson takes only the ASCII stream. All offsets, byte codes,
// run and font IDs and mapped scalars come back from Blood.
let runApi;
function showRuns() {
  const buttons = $("runPieces"), result = $("runText");
  const example = $("runExample").value;
  $("runHint").textContent = {
    simpleRuns: "The same code, 21 in hex, maps to different characters in our two example fonts.",
    identityRuns: "Identity-H groups bytes in pairs. In this example font, 00 01 maps to the single ligature ﬁ.",
    emptyStrokeRuns: "Neither S has a segment to stroke. Both leave the font selected, so (A) maps to α.",
    emptyPathRuns: "Each n discards an empty path. The font stays selected, so (A) still maps to α.",
  }[example];
  buttons.replaceChildren();
  result.textContent = $("runSource").textContent = $("runDetail").textContent = "";
  const bytes = decode(samples[example]);
  const source = new TextDecoder("ascii").decode(bytes);
  try {
    if (!runApi) {
      runApi = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
      runApi.__wasm_call_ctors?.();
    }
    const api = runApi;
    const stride = 9, capacity = 7, words = stride * capacity, offset = words * 4;
    const size = offset + bytes.length;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the text example.");
    try {
      new Uint8Array(api.memory.buffer, p + offset, bytes.length).set(bytes);
      const count = api.sample_runs(p + offset, bytes.length, p, words);
      if (!count || count > capacity) throw Error("Could not assemble the text example.");
      const rows = new Uint32Array(api.memory.buffer, p, stride * count).slice();
      for (let i = 0; i < rows.length; i += stride) {
        const [start, end, run, font, byte, second, n] = rows.subarray(i);
        const value = String.fromCodePoint(...rows.subarray(i + 7, i + 7 + n));
        const label = byte === 256 ? "Adjustment" : byte === 257 ? "Empty" : value === " " ? "Space" : value;
        const button = element("button", "quiet", label);
        button.onclick = () => {
          for (const b of buttons.children) b.setAttribute("aria-pressed", b === button);
          $("runSource").replaceChildren(source.slice(0, start), element("mark", "", source.slice(start, end)),
                                        source.slice(end));
          const code = byte < 256 ? "Code " + hexByte(byte) + (second < 256 ? hexByte(second) : "") : label;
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
}
$("runExample").onchange = showRuns;
$("textRuns").ontoggle = () => {
  if ($("textRuns").open && !$("runPieces").childElementCount) showRuns();
};
