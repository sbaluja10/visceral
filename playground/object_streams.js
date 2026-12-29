// Each Blood call loads the fixture, decodes the stream and looks up both
// members. The display uses ASCII so byte positions match string indices.
$("objectStream").ontoggle = () => {
  const select = $("memberId"), result = $("memberResult");
  if (!$("objectStream").open || select.options.length) return;
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const file = decode(samples.objectFile), size = file.length + 99;
    const p = api.blood_alloc(size, 16) >>> 0;
    if (!p) throw Error("No memory for the object stream.");
    const examples = [];
    try {
      new Uint8Array(api.memory.buffer, p, file.length).set(file);
      const out = p + file.length;
      for (const leadingSpace of [0, 1]) {
        const n = api.objectMembers(p, file.length, out, 99, leadingSpace);
        if (n <= 35 || n > 99) throw Error("Could not read the object stream.");
        examples.push(new Uint8Array(api.memory.buffer, out, n).slice());
      }
    } finally {
      api.blood_free(p, size);
    }
    for (const start of [3, 19]) select.add(new Option(examples[0][start] + " 0 R", start));
    select.add(new Option("7 0 R · offset before space", "space"));
    select.onchange = () => {
      const padded = select.value === "space";
      const data = examples[Number(padded)];
      const [first, subject, generation] = data;
      const source = String.fromCharCode(...data.subarray(35));
      const row = data.subarray(padded ? 3 : Number(select.value));
      const [id, index, offset, start, end, count] = row;
      const literal = String.fromCharCode(...row.subarray(6, 6 + count));
      const value = id === 7 ? "Title “" + literal + "” · Subject " + subject + " " + generation + " R"
        : "String “" + literal + "”";
      result.textContent = "Index " + index + " · First " + first + " + " + offset +
        " · bytes [" + start + ", " + end + ") · " + value;
      const mark = document.createElement("mark");
      mark.textContent = source.slice(start, end);
      $("memberBytes").replaceChildren(source.slice(0, start), mark, source.slice(end));
    };
    select.onchange();
  } catch (error) {
    result.textContent = error.message;
  }
};
