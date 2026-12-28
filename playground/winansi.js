// Decode the fixed lesson locally when opened. Only Blood supplies scalars.
$("winansi").ontoggle = () => {
  if (!$("winansi").open) return;
  const input = decode(samples.winansi);
  const source = new TextDecoder().decode(input);
  const buttons = $("winCodes"), detail = $("winDetail");
  buttons.replaceChildren();
  $("winSource").textContent = source;
  $("winText").textContent = "";
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const words = 36, size = 4 * words + input.length;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Allocation failed");
    let rows;
    try {
      const data = p + 4 * words;
      new Uint8Array(api.memory.buffer, data, input.length).set(input);
      if (api.winansi_sample(data, input.length, p, words) !== 12) throw Error("Incomplete sample");
      rows = new Uint32Array(api.memory.buffer, p, words).slice();
    } finally {
      api.blood_free(p, size);
    }
    for (let i = 0; i < words; i += 3) {
      const [start, end, scalar] = rows.slice(i, i + 3);
      const code = source.slice(start, end);
      $("winText").textContent += String.fromCodePoint(scalar);
      const button = element("button", "quiet", code);
      button.onclick = () => {
        for (const b of buttons.children) b.setAttribute("aria-pressed", b === button);
        $("winSource").replaceChildren(source.slice(0, start), element("mark", "", code), source.slice(end));
        const point = scalar.toString(16).toUpperCase().padStart(4, "0");
        detail.textContent = code + " → U+" + point + " · Bytes [" + start + ", " + end + ")";
      };
      buttons.append(button);
    }
    buttons.children[7].click();
  } catch {
    detail.textContent = "Could not read the WinAnsi sample.";
  }
};
