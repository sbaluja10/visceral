// The selected ASCII fragments are both the Wasm input and the source display.
function showPageTree() {
  if (!$("pageTree").open) return;
  const reverse = $("reverseKids").checked;
  const bytes = atob(samples.pageTree);
  const source = reverse ? bytes.replace("[2 3 R 3 0 R]", "[3 0 R 2 3 R]") : bytes;
  const results = $("treeResults");
  results.replaceChildren();
  $("treeSource").textContent = "";
  try {
    const api = new WebAssembly.Instance(new WebAssembly.Module(decode(wasm))).exports;
    api.__wasm_call_ctors?.();
    const input = new TextEncoder().encode(source);
    const size = input.length + 42;
    const ptr = api.blood_alloc(size, 16) >>> 0;
    if (!ptr) throw Error("No memory for page descriptors.");
    let data;
    try {
      new Uint8Array(api.memory.buffer, ptr, input.length).set(input);
      const out = ptr + input.length;
      if (api.page_tree(ptr, input.length, out, 42) !== 42) throw Error("Walk failed.");
      data = new Uint8Array(api.memory.buffer, out, 42).slice();
    } finally {
      api.blood_free(ptr, size);
    }

    function reference(offset) {
      const id = data[offset] + " " + data[offset + 1];
      const start = source.indexOf(id + " obj ");
      const end = source.indexOf("\n", start);
      if (start < 0 || end < 0) throw Error("Unknown example reference.");
      const link = document.createElement("button");
      link.textContent = id + " R";
      link.onclick = () => {
        for (const button of results.querySelectorAll("button")) {
          button.setAttribute("aria-pressed", String(button === link));
        }
        $("treeSource").textContent = "Bytes [" + start + ", " + end + ")\n" + source.slice(start, end);
      };
      return link;
    }

    for (let i = 0; i < data.length; i += 14) {
      const row = document.createElement("li");
      const title = document.createElement("strong");
      title.append("Page ", reference(i));
      const count = data[i + 9];
      row.append(title, "Parent ", reference(i + 2), document.createElement("br"),
        (data[i + 8] - 1) * 90 + "° from ", reference(i + 4), document.createElement("br"),
        "Resources from ", reference(i + 6), document.createElement("br"),
        count + (count === 1 ? " stream" : " streams"));
      for (let j = 0; j < count; j++) {
        const at = i + 10 + 2 * j;
        row.append(j ? ", " : " · ", data[at] + " " + data[at + 1] + " R");
      }
      results.append(row);
    }
    results.querySelector("button").click();
  } catch (failure) {
    results.replaceChildren();
    $("treeSource").textContent = failure.message;
  }
}

$("pageTree").ontoggle = showPageTree;
$("reverseKids").onchange = showPageTree;
