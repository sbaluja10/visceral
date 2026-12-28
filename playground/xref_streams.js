// Feed the displayed dictionary and decoded bytes to Blood. Only the
// selected row's explanation and hex highlighting are assembled here.
$("xrefStream").ontoggle = () => {
  const select = $("xrefObject"), result = $("xrefResult");
  if (!$("xrefStream").open || select.options.length) return;
  showXrefDocument();
  showPackedPage();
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

// Feed the entire PDF, including the final footer, to document.load.
function showXrefDocument() {
  const source = $("xrefHeaders"), result = $("xrefDocumentResult");
  source.replaceChildren();
  const file = decode(samples.xrefFile);
  if ($("xrefDamage").checked) file[571] ^= 1;
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const size = file.length + 24;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the document.");
    try {
      new Uint8Array(api.memory.buffer, p + 24, file.length).set(file);
      const count = api.xrefDocument(p + 24, file.length, p, 6);
      if (!count) throw Error("Blood rejected the file. No index returned.");
      const [start, stop, root, gen, offset, end] = new Uint32Array(api.memory.buffer, p, 6);
      result.textContent = count + " entries · startxref " + start + " · Root " + root + " " + gen + " R";
      const text = new TextDecoder();
      const mark = document.createElement("mark");
      mark.textContent = text.decode(file.subarray(offset, end));
      source.append("[" + start + ", " + stop + ")\n", text.decode(file.subarray(start, stop)),
        "\n\n[" + offset + ", " + end + ")\n", mark);
    } finally {
      api.blood_free(p, size);
    }
  } catch (error) {
    result.textContent = error.message;
  }
}
$("xrefDamage").onchange = showXrefDocument;

function showPackedPage() {
  const out = $("packedOutput"), result = $("packedResult");
  out.replaceChildren();
  const file = decode(samples.packedFile);
  if ($("packedDamage").checked) file[513] = 0;
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const size = 40 + 256 + file.length;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("Could not allocate the document.");
    try {
      new Uint8Array(api.memory.buffer, p + 296, file.length).set(file);
      const count = api.packedPage(p + 296, file.length, p, 10, p + 40, 256);
      if (!count) throw Error("Blood rejected the file. No page returned.");
      const [root, stream, slot, a, b, c, d, page, start, end] = new Uint32Array(api.memory.buffer, p, 10);
      result.textContent = "Catalog " + root + " · object stream " + stream + " · slot " + slot + " · page " + page;
      const mark = document.createElement("mark");
      mark.textContent = new TextDecoder().decode(new Uint8Array(api.memory.buffer, p + 40, count));
      out.append("File [" + a + ", " + b + ") · decoded catalog [" + c + ", " + d + ")\n",
        "Content [" + start + ", " + end + ")\n", mark);
    } finally {
      api.blood_free(p, size);
    }
  } catch (error) {
    result.textContent = error.message;
  }
}
$("packedDamage").onchange = showPackedPage;
