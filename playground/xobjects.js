function showXObject() {
  if (!$("xobjects").open) return;
  const source = $("xobjectSource"), label = $("xobjectResult");
  source.replaceChildren();
  try {
    const bytes = decode(samples.xobjects);
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const size = bytes.length + 48;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the example.");
    try {
      new Uint8Array(api.memory.buffer, p + 48, bytes.length).set(bytes);
      if (api.xobject(p + 48, bytes.length, $("xobjectPage").selectedIndex, p, 12) !== 12) {
        throw Error("Could not resolve the XObject.");
      }
      const [owner, gen, id, version, dict, start, end, kind, ...values] = new Uint32Array(api.memory.buffer, p, 12);
      const detail = kind === 1 ? "Image · " + values[0] + " × " + values[1]
        : "Form · BBox [" + values.map(n => n - 32768).join(" ") + "]";
      label.textContent = "Resources from " + owner + " " + gen + " R · " + id + " " + version
        + " R · " + detail + " · bytes [" + start + ", " + end + ")";
      const mark = document.createElement("mark");
      const text = atob(samples.xobjects);
      mark.textContent = text.slice(start, end);
      source.append(text.slice(dict, start), mark);
    } finally {
      api.blood_free(p, size);
    }
  } catch (error) {
    label.textContent = error.message;
  }
}
$("xobjects").ontoggle = showXObject;
$("xobjectPage").onchange = showXObject;
