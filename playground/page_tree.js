// Exercise only the built-in typed graph. The displayed ASCII fragments
// supply source locations. The Wasm walker supplies the order and owners.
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
    const ptr = api.blood_alloc(30, 16) >>> 0;
    if (!ptr) throw Error("No memory for page descriptors.");
    let data;
    try {
      if (api.page_tree(ptr, 30, Number(reverse)) !== 30) throw Error("Walk failed.");
      data = new Uint8Array(api.memory.buffer, ptr, 30).slice();
    } finally {
      api.blood_free(ptr, 30);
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

    for (let i = 0; i < data.length; i += 10) {
      const row = document.createElement("li");
      const title = document.createElement("strong");
      title.append("Page ", reference(i));
      const count = data[i + 9];
      row.append(title, "Parent ", reference(i + 2), document.createElement("br"),
        (data[i + 8] - 1) * 90 + "° from ", reference(i + 4), document.createElement("br"),
        "Resources from ", reference(i + 6), document.createElement("br"),
        count + (count === 1 ? " stream" : " streams"));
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
