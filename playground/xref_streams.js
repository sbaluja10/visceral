// Feed the displayed dictionary and decoded bytes to Blood. Only the
// selected row's explanation and hex highlighting are assembled here.
$("xrefStream").ontoggle = () => {
  const select = $("xrefObject"), result = $("xrefResult");
  if (!$("xrefStream").open || select.options.length) return;
  $("xrefSize").textContent = $("xrefClip").checked ? "8" : "12";
  const source = new TextEncoder().encode($("xrefDict").textContent);
  const data = Uint8Array.of(0, 0, 0, 255, 255, 1, 18, 52, 0, 4, 2, 0, 3, 0, 2, 9, 0, 0, 0, 0);
  const hex = Array.from(data, b => b.toString(16).toUpperCase().padStart(2, "0"));
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const size = 80 + source.length + data.length;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the example.");
    try {
      const dict = p + 80, payload = dict + source.length;
      new Uint8Array(api.memory.buffer, dict, source.length).set(source);
      new Uint8Array(api.memory.buffer, payload, data.length).set(data);
      const count = api.xrefRows(dict, source.length, payload, data.length, p, 20);
      if (count < 1 || count > 4) throw Error("Could not read the example.");
      const rows = new Uint32Array(api.memory.buffer, p, count * 5).slice();
      for (let i = 0; i < count; i++) select.add(new Option(rows[5 * i + 1], i));
      select.onchange = () => {
        const i = select.selectedIndex;
        const [width, , kind, field, last] = rows.subarray(5 * i);
        const start = i * width, end = start + width;
        const label = [
          "Free · next " + field + " · generation " + last,
          "File byte " + field + " · generation " + last,
          "Object stream " + field + " · index " + last,
        ][kind] ?? "Null · unknown type " + kind;
        result.textContent = label + " · bytes [" + start + ", " + end + ")";
        const mark = document.createElement("mark");
        mark.textContent = hex.slice(start, end).join(" ");
        $("xrefBytes").replaceChildren(hex.slice(0, start).join(" ") + (start ? " " : ""),
          mark, (end < data.length ? " " : "") + hex.slice(end).join(" "));
      };
      select.onchange();
    } finally {
      api.blood_free(p, size);
    }
  } catch (error) {
    result.textContent = error.message;
  }
};
$("xrefClip").onchange = () => {
  $("xrefObject").replaceChildren();
  $("xrefBytes").replaceChildren();
  $("xrefStream").ontoggle();
};
