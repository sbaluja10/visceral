"use strict";
const $ = id => document.getElementById(id);
const decode = encoded => Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
const hexByte = b => b.toString(16).padStart(2, "0").toUpperCase();
const encoder = new TextEncoder();
const names = ["", "Whitespace", "Delimiter", "Regular"];
const descriptions = {
  0: ["NUL", "Null byte", "PDF treats byte zero as whitespace, even though some languages use it to end a string."],
  9: ["TAB", "Horizontal tab", "A tab separates tokens in outer PDF syntax."],
  10: ["LF", "Line feed", "A line feed is whitespace. It can also mark the end of a line."],
  11: ["VT", "Vertical tab", "PDF leaves vertical tab out of its six whitespace bytes. It counts as regular."],
  12: ["FF", "Form feed", "Form feed is one of the six PDF whitespace bytes."],
  13: ["CR", "Carriage return", "CR is whitespace. A later tokenizer can pair it with LF as a single line ending."],
  32: ["␣", "Space", "In outer syntax a space separates tokens. Inside a literal string it can be data."],
  37: ["%", "Percent sign", "In outer syntax this starts a comment. In a literal string it can be part of the text."],
  40: ["(", "Opening parenthesis", "This delimiter can open a literal string. Balanced parentheses inside it are part of the value."],
  41: [")", "Closing parenthesis", "An unescaped closing parenthesis can end a literal string."],
  47: ["/", "Forward slash", "A slash introduces a PDF name. For example, /F1 can refer to a font."],
  60: ["<", "Left angle bracket", "One opens a hexadecimal string. Two can open a dictionary."],
  62: [">", "Right angle bracket", "One closes a hexadecimal string. Two can close a dictionary."],
  91: ["[", "Opening bracket", "In outer syntax this marks the start of an array."],
  93: ["]", "Closing bracket", "In outer syntax this marks the end of an array."],
  123: ["{", "Opening brace", "PDF reserves braces as delimiters. They also appear in calculator functions."],
  125: ["}", "Closing brace", "PDF reserves braces as delimiters. They also appear in calculator functions."],
};

function describe(b) {
  if (descriptions[b]) return descriptions[b];
  if (b < 32 || b >= 127) {
    return ["·", "Byte 0x" + hexByte(b), "This value is outside both special byte sets. A byte by itself does not specify a character encoding."];
  }
  const char = String.fromCharCode(b);
  const kind = /[0-9]/.test(char) ? "Digit" : /[A-Z]/.test(char) ? "Capital" : /[a-z]/.test(char) ? "Lowercase" : "Character";
  return [char, kind + " " + char, "This byte can be part of a token. The classifier alone cannot tell which token it belongs to."];
}

const PAGE = 48;
const inspectionCheckboxes = [$("allowHybrid"), $("allowLinearized"), $("allowLinearizedRowStart"),
  $("allowCompactObjectZero"), $("allowWideSimpleCodespace"), $("allowMissingDescriptorType"),
  $("allowStandardType1"), $("allowStandardSymbolic"), $("allowConfirmedWinAnsi"), $("allowToUnicodeGaps"), $("allowPstricksBullet"), $("allowTs1"), $("allowEcTypewriter"), $("allowAdobeCid"), $("allowGlyphSequences"), $("allowPathRecovery")];
const inspectionOptions = [...inspectionCheckboxes, $("flateEol")];
function resetInspectionOptions() {
  for (const option of inspectionCheckboxes) option.checked = false;
  $("flateEol").value = "strict";
  $("usePageSettings").checked = false;
}
const FILE_LIMIT = 8 * 1024 * 1024;
const EDIT_LIMIT = 16 * 1024;
let mode = "tour", format = "text", at = 0;
let bytes = new Uint8Array(), labels = new Uint8Array();
let revision = 0, reading = 0, engine, ready = false, failure;
let inspectedFile, pageJob;
const editor = $("source");
const highlight = $("highlight");
let ranges = [];

let inputError = "";
function error(message) {
  if (mode === "explore") inputError = message;
  message = failure || message;
  $("error").textContent = message;
  $("error").hidden = !message;
}

function paint(focus = false) {
  const size = labels.length;
  const page = Math.floor(at / PAGE) * PAGE;
  $("length").textContent = size.toLocaleString() + (size === 1 ? " byte" : " bytes");
  $("detail").hidden = !size;
  $("noByte").hidden = $("empty").hidden = !!size;
  $("prev").disabled = !size || at === 0;
  $("next").disabled = !size || at === size - 1;
  $("pages").hidden = size <= PAGE;
  $("backPage").disabled = !page;
  $("nextPage").disabled = page + PAGE >= size;
  $("offset").max = Math.max(0, size - 1);
  $("offset").value = at;
  const cells = document.createDocumentFragment();
  for (let i = page; i < Math.min(page + PAGE, size); i++) {
    const button = document.createElement("button");
    const value = bytes[i];
    const glyph = describe(value)[0];
    const label = names[labels[i]];
    button.className = "cell " + label.toLowerCase() + (glyph.length > 1 ? " long" : "");
    button.textContent = glyph;
    const hex = document.createElement("small");
    hex.textContent = hexByte(value);
    button.append(hex);
    button.dataset.index = i;
    button.tabIndex = at === i ? 0 : -1;
    button.setAttribute("aria-pressed", String(at === i));
    button.setAttribute("aria-label", "Byte " + i + ", hex " + hex.textContent + ", " + label);
    cells.append(button);
  }
  $("cells").replaceChildren(cells);
  for (const token of $("contentTokens").children) {
    token.setAttribute("aria-pressed", String(at >= token.dataset.start && at < token.dataset.end));
  }
  highlight.replaceChildren();
  $("literal").hidden = true;
  $("hexResult").hidden = true;
  if (!size) return;
  const b = bytes[at], label = names[labels[at]];
  if (!$("editor").hidden && mode === "explore") {
    markSource(label);
    if (b === 40) engine.postMessage({ action: "literal", id: revision, start: at, bytes });
    if (b === 60) engine.postMessage({ action: "hexString", id: revision, start: at, bytes });
  }
  const [symbol, title, detail] = describe(b);
  $("loupe").className = label.toLowerCase();
  $("position").textContent = "Byte " + at;
  $("glyph").textContent = symbol;
  $("glyph").className = symbol.length > 1 ? "long" : "";
  $("category").textContent = label;
  $("name").textContent = title;
  $("reason").textContent = detail;
  $("hexValue").textContent = "0x" + hexByte(b);
  $("decimal").textContent = b;
  $("binary").textContent = b.toString(2).padStart(8, "0");
  if (focus) $("cells").querySelector('[aria-pressed="true"]').focus();
}

function move(index, focus = false) {
  at = Math.max(0, Math.min(index, labels.length - 1));
  paint(focus);
}

let tjWorker;
function showTj(input) {
  const worker = tjWorker = spawnWorker($("pdf").textContent);
  worker.onerror = () => {
    if (worker !== tjWorker) return;
    worker.terminate();
    tjWorker = null;
    error("Cannot start the TJ example.");
  };
  worker.onmessage = ({ data }) => {
    if (worker !== tjWorker) return;
    worker.terminate();
    tjWorker = null;
    if (data.error) return error(data.error);
    $("tjItems").replaceChildren(...data.rows.map(([start, end, value]) => {
      const button = document.createElement("button");
      button.className = "quiet";
      button.textContent = value + " [" + start + ", " + end + ")";
      button.onclick = () => move(start, true);
      return button;
    }));
    $("tjLesson").hidden = false;
  };
  worker.postMessage({ action: "tj", input, wasm: decode(wasm) });
}

function invalidate() {
  $("xref").hidden = true;
  tjWorker?.terminate();
  tjWorker = null;
  $("tjLesson").hidden = true;
  $("contentLesson").hidden = true;
  $("contentTokens").replaceChildren();
  $("objects").hidden = true;
  $("objectNodes").replaceChildren();
  $("decoded").textContent = "";
  revision++;
  at = 0;
  labels = new Uint8Array();
  for (const name of names.slice(1)) $(name.toLowerCase()).textContent = "0";
  paint();
}

function classify(input, index = 0) {
  invalidate();
  error("");
  bytes = input;
  if (!bytes.length) return;
  at = Math.min(index, bytes.length - 1);
  if (ready) requestClasses();
}

const groupProfiles = { moves: "text", shows: "text", extended: "extended", extgstate: "extended", shading: "extended", dashes: "extended", colourSpaces: "extended" };

function requestClasses() {
  const sample = $("examples").value;
  engine.postMessage({
    id: revision, action: "classify", bytes, decodedPage: showingPage(),
    content: sample === "signed" || sample === "marked" ? sample : groupProfiles[sample] || null,
    ascii85: !$("ascii85").hidden,
    chain: !$("chainHint").hidden,
    png: !$("pngHint").hidden,
    objects: !$("editor").hidden,
  });
}

function previewByte(b) {
  if (b === 92) return "\\\\";
  return b >= 32 && b <= 126 ? String.fromCharCode(b) : "\\x" + hexByte(b);
}

function showContent(spans, preview = null) {
  const sample = $("examples").value;
  const marked = !preview && sample === "marked";
  const groups = Boolean(groupProfiles[sample]);
  const extended = groupProfiles[sample] === "extended";
  $("spanTitle").textContent = groups ? "Operand groups" : "Content tokens";
  if (marked) {
    $("spanTitle").textContent = "Marked content";
    $("spanHint").textContent = "ActualText bytes from Blood · " + Array.from(spans.subarray(12), hexByte).join(" ") +
      ". Select a range to inspect the source. No replacement is applied.";
    spans = spans.subarray(0, 12);
  } else if (preview) {
    $("spanTitle").textContent = "Page " + inspectedFile.number + " tokens";
    $("spanHint").textContent = [
      spans.length ? "Select a token to find its first byte. Each range excludes the end offset. Operator names are unverified." : "No tokens on this page.",
      "Showing the first " + spans.length / 3 + " tokens. The next starts at byte " + preview.stop + ".",
      "Blood stopped at byte " + preview.stop + " on unsupported or malformed syntax. You can still inspect every byte.",
    ][preview.status];
  } else if (sample === "shading") {
    $("spanHint").textContent = "Select /S#31 sh to find the shading name S1. Blood checks the group without drawing the gradient. The following Tj still uses font F.";
  } else if (sample === "extgstate") {
    $("spanHint").textContent = "Select /a#30 gs to find the resource name and operator. This fragment leaves the resource unresolved, so Q restores the font before Tj. In a PDF, the page inspector checks whether the state sets /Font.";
  } else if (sample === "dashes") {
    $("spanHint").textContent = "Each d takes two operands. The array gives alternating dash and gap lengths. The phase sets the starting offset. Select [] 0 d to find the solid-line reset.";
  } else if (sample === "colourSpaces") {
    $("spanHint").textContent = "cs selects DeviceRGB for fills. #47 spells G. The three numbers before sc set the fill colour. CS selects a named stroke space, C0, until Q restores DeviceGray. Blood checks the groups without resolving C0.";
  } else if (extended) {
    $("spanHint").textContent = "This example uses the Extended profile. Between q and Q, cm and Tm each take six numbers. Select a group to see its first byte. The end offset is exclusive.";
  } else {
    $("spanHint").textContent = groups
      ? "Blood checks each instruction and groups the operator with its operands. Select a group to see its first byte. The end offset is exclusive."
      : "Blood returns the kind and span of each token. Select a token to inspect its first byte. The end offset is exclusive.";
  }
  const kinds = marked ? ["Tag", "ActualText", "Begin", "End"] :
    groups ? Array.from({ length: extended ? 7 : 3 }, (_, n) => n === 1 ? "1 operand" : n + " operands") :
    ["", "Integer", "Real", "Operator", "Name", "Literal", "Hex string", "Array open", "Array close",
      "Dictionary open", "Dictionary close", "Boolean", "Null"];
  const tokens = document.createDocumentFragment();
  let previous = 0;
  for (let i = 0; i < spans.length; i += 3) {
    const kind = kinds[spans[i]], start = spans[i + 1], end = spans[i + 2];
    if (!kind || start < previous || start >= end || end > bytes.length) return error("Invalid token span.");
    const token = document.createElement("button");
    token.className = "quiet";
    token.dataset.start = start;
    token.dataset.end = end;
    // File strings can contain binary data. Show a bounded, escaped prefix.
    token.textContent = preview
      ? Array.from(bytes.subarray(start, Math.min(start + 48, end)), previewByte).join("") + (end - start > 48 ? "…" : "")
      : new TextDecoder().decode(bytes.subarray(start, end));
    const caption = document.createElement("small");
    caption.textContent = kind + " [" + start + ", " + end + ")";
    token.append(caption);
    token.onclick = () => move(start);
    tokens.append(token);
    previous = end;
  }
  $("contentTokens").replaceChildren(tokens);
  $("contentLesson").hidden = false;
}

const objectSource = "%PDF-1.7\n29 4 obj\r\n-76 %endobj\nendobj\n";
function resolveExample() {
  $("objectSource").textContent = objectSource;
  $("resolved").textContent = "Resolving…";
  engine.postMessage({ action: "resolve", bytes: encoder.encode(objectSource), generation: Number($("reference").value) });
}

function handleMessage({ data }) {
  if (data.action === "resolve") {
    $("objectSource").textContent = objectSource;
    if (data.status === 2) {
      $("resolved").textContent = "Null · stale generation";
    } else if (data.status === 1) {
      const [start, from, to, end] = data.span;
      const mark = document.createElement("mark");
      mark.textContent = objectSource.slice(from, to);
      $("objectSource").replaceChildren(objectSource.slice(0, from), mark, objectSource.slice(to));
      $("resolved").textContent = `Object [${start}, ${end}) · body [${from}, ${to})`;
    } else {
      $("resolved").textContent = "Could not resolve this object.";
    }
    return;
  }
  if (data.action === "init") {
    if (data.error) return engineError(data.error);
    try {
      setupLesson(data);
      showExtraction(data.rows);
      setupMatrices(data.matrices);
    } catch (err) { return engineError(err.message); }
    ready = true;
    $("scanMode").disabled = $("textMode").disabled = false;
    for (const option of inspectionOptions) option.disabled = false;
    $("extractAll").disabled = $("extractRace").disabled = false;
    $("inspectPage").disabled = $("inspectRace").disabled = false;
    $("reference").disabled = false;
    $("reference").onchange = resolveExample;
    resolveExample();
    $("status").textContent = "Wasm ready";
    $("status").className = "status ok";
    if (bytes.length) requestClasses();
    return;
  }
  if (data.id !== revision) return;
  if (data.action === "literal") {
    if (data.start !== at || mode !== "explore") return;
    const value = data.result;
    $("literalSpan").textContent = data.error || (value
      ? "Source [" + at + ", " + value.end + ") · " + value.written + " decoded " +
        (value.written === 1 ? "byte" : "bytes")
      : "Unfinished string starting at byte " + at + ".");
    $("literalBytes").textContent = value
      ? Array.from(value.preview, hexByte).join(" ") + (value.written > value.preview.length ? " …" : "")
      : "";
    if (value) {
      for (const cell of $("cells").children) {
        if (+cell.dataset.index >= at && +cell.dataset.index < value.end) cell.classList.add("inLiteral");
      }
    }
    $("literal").hidden = false;
    return;
  }
  if (data.action === "hexString") {
    if (data.start !== at || mode !== "explore") return;
    const errors = ["Input too long", "Invalid hex digit", "Dictionary opener (<<)", "Missing closing >", "Output too small"];
    $("hexResult").hidden = false;
    $("hexSpan").textContent = data.end
      ? `Source [${at}, ${data.end}) · ${data.decoded.length} decoded`
      : `From byte ${at}`;
    $("hexBytes").textContent = data.end
      ? Array.from(data.decoded, hexByte).join(" ") || "Empty string"
      : data.error || errors[data.code];
    for (const cell of $("cells").children) {
      const i = Number(cell.dataset.index);
      cell.classList.toggle("hex-source", i >= at && i < data.end);
    }
    return;
  }
  if (data.error) return error(data.error);
  if (data.ascii85) {
    const { rejected, size, preview } = data.ascii85;
    if (data.ascii85.chainError) {
      $("decoded").textContent = "Chain rejected the input. Check the encoding and the 64 KiB limits.";
    } else if (rejected) {
      $("decoded").textContent = `Rejected after ${rejected} input bytes.`;
    } else {
      const hex = Array.from(preview, hexByte).join(" ");
      const text = Array.from(preview, b => b >= 32 && b < 127 ? String.fromCharCode(b) : "·").join("");
      const more = size > preview.length ? " …" : "";
      $("decoded").textContent = `Input [0, ${bytes.length}) → ${size} bytes\n${hex}${more}\n${text}${more}`;
    }
  }
  if (data.tree) {
    for (const row of data.tree.trim().split("\n")) {
      const [start, end, ...label] = row.split(" ");
      const button = document.createElement("button");
      button.className = "quiet";
      button.textContent = label.join(" ") + " [" + start + ", " + end + ")";
      button.onclick = () => move(Number(start), true);
      $("objectNodes").append(button);
    }
    $("objects").hidden = false;
  }
  labels = data.result;
  if (data.section) {
    const { count, offset, dictionary } = data.section;
    $("rowCount").textContent = count.toLocaleString() + (count === 1 ? " entry" : " entries");
    $("xrefOffset").textContent = "xref · " + offset;
    $("xrefOffset").onclick = () => move(offset);
    $("dictionaryOffset").textContent = "Trailer dictionary · " + dictionary;
    $("dictionaryOffset").onclick = () => move(dictionary);
    const { revisions, size, root, generation, address } = data.section;
    $("indexStatus").textContent = revisions
      ? revisions + (revisions === 1 ? " revision" : " revisions") + " · " + size + " indexed"
      : "Latest section only. Document index unavailable.";
    $("rootOffset").hidden = !revisions;
    $("rootOffset").textContent = revisions ? "Root " + root + " " + generation + " R · " + address : "";
    $("rootOffset").onclick = revisions ? () => move(address) : null;
    $("xref").hidden = false;
  }
  if ($("examples").value === "tj") showTj(bytes);
  if (data.spans) showContent(data.spans);
  if (showingPage()) {
    const { preview } = inspectedFile.page;
    showContent(preview.spans, preview);
  }
  const counts = [0, 0, 0, 0];
  for (const label of labels) counts[label]++;
  for (let i = 1; i < 4; i++) $(names[i].toLowerCase()).textContent = counts[i].toLocaleString();
  paint();
}

function engineError(message) {
  ready = false;
  clearDocument();
  cancelPage();
  for (const option of inspectionOptions) option.disabled = true;
  $("extractRace").disabled = true;
  $("pageChoice").disabled = $("inspectPage").disabled = $("inspectRace").disabled = true;
  pauseTour();
  stopRace();
  for (const id of ["play", "nextStep", "previousStep", "start", "compare", "choose", "raceFile", "textMode", "scanMode"]) $(id).disabled = true;
  failure = message || "Cannot start the worker. Enable JavaScript, WebAssembly and local workers.";
  invalidate();
  $("status").textContent = "Wasm unavailable";
  $("status").className = "status";
  error(failure);
}

function show(modeName) {
  if (mode === modeName) return;
  if (mode === "explore") {
    reading++;
    clearDocument();
    cancelPage();
  }
  pauseTour();
  if (raceRunning) cancelRace();
  mode = modeName;
  document.querySelectorAll("[data-view]").forEach(button => {
    const id = button.dataset.view;
    button.setAttribute("aria-pressed", String(id === mode));
    $(id).hidden = id !== mode;
  });
  $("scope").textContent = {
    tour: "Sample PDF · 624 bytes",
    race: $("workload").textContent,
    explore: "Byte classes · ISO 32000-1 §7.2.2",
  }[mode];
  $("compare").hidden = mode === "race";
  $("drop").textContent = mode === "explore" ? "Drop a PDF to inspect its bytes" : "Drop a PDF to compare";
  error(mode === "explore" ? inputError : "");
  if (mode === "explore") paint();
}

function setFormat(next) {
  format = next;
  const hex = next === "hex";
  $("text").setAttribute("aria-pressed", String(!hex));
  $("hex").setAttribute("aria-pressed", String(hex));
  editor.placeholder = hex ? "Enter hexadecimal byte pairs" : "Type or paste PDF syntax";
  $("sourceNote").hidden = !hex;
  $("sourceNote").textContent = "Hex input preserves every byte. Text mode requires lossless UTF-8 without control bytes other than TAB and LF.";
}

function canEditText(input) {
  if (input.some(b => b < 32 && b !== 9 && b !== 10 || b === 127)) return false;
  try {
    new TextDecoder("utf-8", { fatal: true }).decode(input);
    return true;
  } catch {
    return false;
  }
}

function setEditor(input, next) {
  setFormat(next);
  editor.value = next === "text"
    ? new TextDecoder("utf-8", { ignoreBOM: true }).decode(input)
    : Array.from(input, (b, i) => (i === 0 ? "" : i % 12 ? " " : "\n") + hexByte(b)).join("");
  editor.scrollTop = editor.scrollLeft = 0;
  indexSource();
}

// Textarea offsets use UTF-16. Each UTF-8 byte points to its full source character.
function indexSource() {
  const value = editor.value;
  const count = value.split("\n").length;
  $("lines").textContent = Array.from({ length: count }, (_, i) => i + 1).join("\n");
  $("lines").scrollTop = editor.scrollTop;
  ranges = [];
  if (format === "hex") {
    const digits = Array.from(value.matchAll(/[0-9a-f]/gi), match => match.index);
    for (let i = 0; i < digits.length; i += 2) ranges.push([digits[i], digits[i + 1] + 1]);
  } else {
    let offset = 0;
    for (const char of value) {
      const span = [offset, offset + char.length];
      const length = char.charCodeAt(0) < 128 ? 1 : encoder.encode(char).length;
      for (let i = 0; i < length; i++) ranges.push(span);
      offset += char.length;
    }
  }
}

function syncScroll() {
  $("lines").scrollTop = highlight.scrollTop = editor.scrollTop;
  highlight.scrollLeft = editor.scrollLeft;
}

function markSource(label) {
  const [start, end] = ranges[at];
  const value = editor.value;
  const mark = document.createElement("mark");
  mark.className = label.toLowerCase();
  mark.textContent = value.slice(start, end).replace("\n", " \n");
  highlight.replaceChildren(value.slice(0, start), mark, value.slice(end), "\u200b");
  if (document.activeElement !== editor) {
    const y = mark.offsetTop, x = mark.offsetLeft;
    if (y < editor.scrollTop || y + mark.offsetHeight > editor.scrollTop + editor.clientHeight)
      editor.scrollTop = y - editor.clientHeight / 2;
    if (x < editor.scrollLeft || x + mark.offsetWidth > editor.scrollLeft + editor.clientWidth)
      editor.scrollLeft = x - editor.clientWidth / 2;
  }
  syncScroll();
}

function readEditor() {
  if (editor.value.length > 4 * EDIT_LIMIT) throw new Error("Input too long. Open a file for larger data.");
  if (format === "text") return encoder.encode(editor.value);
  const value = editor.value.replace(/\s/g, "");
  if (value.length % 2 || /[^0-9a-f]/i.test(value)) throw new Error("Use complete hexadecimal pairs, for example 00 09 20.");
  return Uint8Array.from(value.match(/../g) || [], pair => parseInt(pair, 16));
}

function cursorOffset() {
  const prefix = editor.value.slice(0, editor.selectionStart);
  return format === "text" ? encoder.encode(prefix).length : Math.floor(prefix.replace(/\s/g, "").length / 2);
}

function edit() {
  reading++;
  $("examples").value = "custom";
  try {
    const input = readEditor();
    if (input.length > EDIT_LIMIT) throw new Error("The editor accepts up to 16 KiB. Open a file for larger data.");
    indexSource();
    classify(input, cursorOffset());
  } catch (err) {
    $("lines").textContent = "";
    bytes = new Uint8Array();
    invalidate();
    error(err.message);
  }
}

function loadSample(id, index = id === "hello" ? 3 : 0) {
  reading++;
  cancelPage();
  clearDocument();
  inspectedFile = null;
  resetInspectionOptions();
  const sample = decode(samples[id]);
  $("examples").value = id;
  const chain = id === "chain" || id === "png";
  $("ascii85").hidden = id !== "ascii85" && !chain;
  $("filterLabel").textContent = chain ? "ASCII85Decode → FlateDecode · Blood" : "ASCII85Decode · Blood";
  $("chainHint").hidden = !chain;
  $("pngHint").hidden = id !== "png";
  $("asciiHint").hidden = chain;
  $("editor").hidden = $("formatSwitch").hidden = false;
  $("file").hidden = true;
  setEditor(sample, canEditText(sample) && id !== "file" ? "text" : "hex");
  classify(sample, index);
}

function showingPage() {
  return inspectedFile?.page?.bytes === bytes;
}

function showPageText(text) {
  $("pageText").hidden = !text;
  $("pageTextStatus").textContent = "";
  $("pageTextSummary").textContent = "Text sources";
  $("pageTextValue").textContent = "";
  $("pageTextLinks").replaceChildren();
  $("pageTextDetails").open = false;
  $("pageTextDetails").hidden = true;
  if (!text) return;
  if (text.message) {
    $("pageTextStatus").textContent = "Unicode unavailable · " + text.message;
    return;
  }
  const { value, count, missed, replacements, links, groups } = text;
  const missing = missed ? ` · ${missed} unmapped code${missed === 1 ? "" : "s"} omitted` : "";
  const replaced = replacements ? ` · ${replacements} replacement${replacements === 1 ? "" : "s"}` : "";
  $("pageTextStatus").textContent = count || missed || replacements
    ? `Unicode in content order · ${count} scalar${count === 1 ? "" : "s"}${replaced}${missing}`
    : "No text on this page";
  $("pageTextValue").textContent = value;
  $("pageTextDetails").hidden = !groups;
  if (groups > links.length) $("pageTextSummary").textContent += ` · Showing ${links.length} of ${groups}`;
  for (const { start, end, from, to, label } of links) {
    const button = document.createElement("button");
    button.className = "quiet";
    button.textContent = `${label} · Decoded [${start}, ${end}) → scalars [${from}, ${to})`;
    button.onclick = () => move(start, true);
    $("pageTextLinks").append(button);
  }
}

function showFile(decoded) {
  const { raw, page, number } = inspectedFile;
  const input = decoded ? page.bytes : raw;
  const origin = decoded ? `Blood · Page ${number} of ${page.count} · ${page.object} ${page.generation} R` : "";
  $("filesize").textContent = decoded
    ? origin + (page.sources.length ? ` · ${input.length.toLocaleString()} decoded bytes` : " · No /Contents")
    : input.length.toLocaleString() + " bytes · Original file · Blood reads PDFs locally.";
  if (decoded && page.zeroGeneration !== 65535)
    $("filesize").textContent += ` · Object 0 free, generation ${page.zeroGeneration}`;
  $("inspectPage").textContent = decoded ? "Back to raw file" : "Inspect page " + number;
  showPageText(decoded ? page.text : null);
  $("pageSources").replaceChildren();
  $("pageSources").hidden = !decoded || !page.sources.length;
  if (decoded) {
    for (const { id, gen, from, to, start, end, form } of page.sources) {
      const button = document.createElement("button");
      button.className = "quiet";
      button.textContent = `${form ? "Form " : ""}${id} ${gen} R · Decoded [${start}, ${end}) → file [${from}, ${to})`;
      button.onclick = () => {
        inspectedFile.rawOffset = from;
        showFile(false);
      };
      $("pageSources").append(button);
    }
  }
  classify(input, decoded ? 0 : inspectedFile.rawOffset);
  if (decoded && !input.length) showContent(page.preview.spans, page.preview);
}

function inspectionInput() {
  const input = { raw: inspectedFile.raw, wasm: decode(wasm), flateEol: $("flateEol").value };
  for (const option of inspectionCheckboxes) input[option.id] = option.checked;
  return input;
}

let documentJob;
function stopDocument(message) {
  if (documentJob) {
    clearTimeout(documentJob.timer);
    documentJob.worker.terminate();
    documentJob = null;
  }
  $("documentProgress").hidden = $("cancelExtraction").hidden = true;
  $("extractAll").disabled = !ready;
  $("documentStatus").textContent = message;
}

function clearDocument() {
  stopDocument("");
  const download = $("downloadText");
  if (download.hasAttribute("href")) URL.revokeObjectURL(download.href);
  download.removeAttribute("href");
  download.hidden = true;
  $("documentValue").textContent = "";
  $("documentIssues").replaceChildren();
  $("documentIssues").hidden = true;
}

function extractDocument() {
  if (!ready || !inspectedFile || documentJob) return;
  cancelPage();
  clearDocument();
  const progress = $("documentProgress");
  const issues = $("documentIssues");
  const parts = [];
  let total = 0, done = 0, blank = 0, size = 0, preview = "";
  const previewLimit = 128 * 1024;
  function finish() {
    const partial = issues.childElementCount > 0;
    const download = $("downloadText");
    const name = inspectedFile.name.replace(/\.pdf$/i, "") || "document";
    download.download = name + (partial ? ".partial.txt" : ".txt");
    download.textContent = partial ? "Download partial .txt" : "Download .txt";
    download.href = URL.createObjectURL(new Blob(parts, { type: "text/plain;charset=utf-8" }));
    download.hidden = false;
    // Keep large files out of the layout engine. Never split a surrogate pair.
    const clipped = preview.length > previewLimit;
    $("documentValue").textContent = preview.slice(0, previewLimit).replace(/[\uD800-\uDBFF]$/, "");
    stopDocument(`${done} of ${total} ${total === 1 ? "page" : "pages"} processed · ${blank} without text` +
      (partial ? ` · ${issues.childElementCount} with errors or missing characters` : "") +
      (partial ? " · Incomplete extraction" : "") +
      (blank ? " · Text may be missing. Scanned pages need OCR." : "") +
      " · Check word spacing, reading order and form values against the PDF." +
      (clipped ? " · Preview shortened. Download for all pages." : ""));
  }

  try {
    const worker = spawnWorker();
    const job = documentJob = { worker };
    $("extractAll").disabled = true;
    progress.hidden = $("cancelExtraction").hidden = false;
    progress.removeAttribute("value");
    function next() {
      $("documentStatus").textContent = total ? `Reading page ${done + 1} of ${total}…` : "Reading page 1…";
      job.timer = setTimeout(() => {
        if (documentJob === job) stopDocument(`Stopped on page ${done + 1}. Reading took longer than five seconds.`);
      }, 5000);
      worker.postMessage({ action: "documentPage", index: done, ...(done ? {} : { ...inspectionInput(), usePageSettings: $("usePageSettings").checked }) });
    }
    worker.onerror = worker.onmessageerror = () => {
      if (documentJob === job) stopDocument(`The reader stopped on page ${done + 1}.`);
    };
    worker.onmessage = ({ data }) => {
      if (documentJob !== job) return;
      clearTimeout(job.timer);
      if (data.error || !data.count || (total && data.count !== total)) {
        return stopDocument(`Stopped on page ${done + 1}. ` + (data.error || data.note || "Invalid page count."));
      }
      total = data.count;
      const issue = data.note || (data.missed ? `${data.missed} unmapped character code${data.missed === 1 ? "" : "s"}` : "");
      const value = data.value || "";
      let section = done ? "\n\f\n" : "";
      if (issue) {
        const item = document.createElement("li");
        item.textContent = `Page ${done + 1} · ${issue}`;
        issues.append(item);
        issues.hidden = false;
        section += `[${item.textContent}]\n`;
      } else if (!value.trim()) blank++;
      section += value;
      const encoded = encoder.encode(section);
      size += encoded.length;
      if (size > 32 * 1024 * 1024) return stopDocument(`Stopped on page ${done + 1}. Text exceeds 32 MiB.`);
      parts.push(encoded);
      if (preview.length <= previewLimit) preview += section;
      progress.max = total;
      progress.value = ++done;
      if (done === total) finish();
      else next();
    };
    next();
  } catch {
    stopDocument("Couldn’t start the Blood document reader.");
  }
}

$("usePageSettings").onchange = clearDocument;
$("extractAll").onclick = extractDocument;
$("cancelExtraction").onclick = () => {
  clearDocument();
  $("documentStatus").textContent = "Cancelled";
};

function cancelPage() {
  if (!pageJob) return;
  clearTimeout(pageJob.timer);
  pageJob.worker.terminate();
  pageJob = null;
  $("pageChoice").disabled = $("inspectPage").disabled = !ready;
  $("inspectPage").textContent = "Inspect page " + inspectedFile.number;
}

function inspectPage() {
  if (!ready || !inspectedFile || pageJob) return;
  if (showingPage()) return showFile(false);
  const { number } = inspectedFile;
  if (inspectedFile.page?.number === number) {
    inspectedFile.rawOffset = at;
    return showFile(true);
  }
  error("");
  try {
    const worker = spawnWorker();
    const job = pageJob = { worker };
    function finish(data) {
      if (pageJob !== job) return;
      cancelPage();
      if (data.count > 1 && !$("pageChoice").length) {
        for (let i = 1; i <= data.count; i++) $("pageChoice").add(new Option(i, i));
        $("pagePicker").hidden = false;
      }
      if (!data.bytes) return error(`Blood · Couldn’t decode page ${number}. ${data.note || data.error}`);
      inspectedFile.rawOffset = at;
      inspectedFile.page = { ...data, number };
      showFile(true);
    }
    $("pageChoice").disabled = $("inspectPage").disabled = true;
    $("inspectPage").textContent = "Reading page…";
    worker.onmessage = e => finish(e.data);
    worker.onerror = () => finish({ error: "The page worker stopped." });
    job.timer = setTimeout(() => finish({ note: "Reading took longer than five seconds." }), 5000);
    worker.postMessage({ action: "inspect", index: number - 1, ...inspectionInput() });
  } catch {
    cancelPage();
    error("Couldn’t start the Blood page reader.");
  }
}

$("pageChoice").onchange = () => {
  if (!ready || !inspectedFile || pageJob) return;
  inspectedFile.number = Number($("pageChoice").value);
  if (showingPage()) showFile(false);
  inspectPage();
};

function resetPage() {
  clearDocument();
  inspectedFile.page = null;
  inspectedFile.number = 1;
  $("pagePicker").hidden = true;
  $("pageChoice").replaceChildren();
  showFile(false);
}

for (const option of inspectionOptions) option.onchange = () => {
  if (!inspectedFile) return;
  cancelPage();
  if (!showingPage()) inspectedFile.rawOffset = at;
  resetPage();
};

function inspectFile(name, raw) {
  reading++;
  cancelPage();
  resetInspectionOptions();
  inspectedFile = { name, raw, rawOffset: 0 };
  // Larger PDFs reach the explorer through the full-document race only.
  $("inspectPage").hidden = raw.length > FILE_LIMIT;
  for (const option of document.querySelectorAll("#file .inspectionOption")) option.hidden = raw.length > FILE_LIMIT;
  $("editor").hidden = $("sourceNote").hidden = $("formatSwitch").hidden = true;
  $("ascii85").hidden = true;
  $("file").hidden = false;
  $("examples").value = "custom";
  $("filename").textContent = name;
  resetPage();
}

async function openFile(file) {
  if (!file) return;
  show("explore");
  if (documentJob) clearDocument();
  cancelPage();
  const token = ++reading;
  if (file.size > FILE_LIMIT || !file.size) return error("Choose a non-empty file up to 8 MiB. The current input is unchanged.");
  try {
    const raw = new Uint8Array(await file.arrayBuffer());
    if (token !== reading) return;
    inspectFile(file.name, raw);
  } catch {
    if (token === reading) error("Couldn't read that file.");
  }
}

document.querySelectorAll("[data-view]").forEach(b => b.onclick = () => show(b.dataset.view));
$("examples").onchange = e => loadSample(e.target.value);
$("open").onclick = () => $("upload").click();
$("inspectPage").onclick = inspectPage;
$("upload").onchange = e => { openFile(e.target.files[0]); e.target.value = ""; };
$("clear").onclick = () => loadSample("hello");
document.ondragover = e => {
  if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); $("drop").hidden = false; }
};
document.ondragleave = e => { if (!e.relatedTarget) $("drop").hidden = true; };
document.ondrop = e => {
  if (!e.dataTransfer.files.length) return;
  e.preventDefault();
  $("drop").hidden = true;
  if (mode === "explore") openFile(e.dataTransfer.files[0]);
  else compareFile(e.dataTransfer.files[0]);
};

editor.oninput = edit;
editor.onscroll = syncScroll;
editor.onclick = editor.onkeyup = () => { if (labels.length) move(cursorOffset()); };
for (const next of ["hex", "text"]) {
  $(next).onclick = () => {
    if (next === format) return;
    try {
      const input = readEditor();
      if (input.length > EDIT_LIMIT) return;
      if (next === "text" && !canEditText(input)) return error("These bytes cannot be edited losslessly as text. Use Hex.");
      setEditor(input, next);
      paint();
      error("");
    } catch (err) { error(err.message); }
  };
}

$("cells").onclick = e => {
  const cell = e.target.closest(".cell");
  if (cell) move(Number(cell.dataset.index), true);
};
$("cells").onkeydown = e => {
  const width = parseInt(getComputedStyle($("cells")).getPropertyValue("--cols"), 10);
  const shift = { ArrowUp: -width, ArrowDown: width, ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (shift) { e.preventDefault(); move(at + shift, true); }
};
$("prev").onclick = () => move(at - 1);
$("next").onclick = () => move(at + 1);
$("backPage").onclick = () => move(at - PAGE);
$("nextPage").onclick = () => move(Math.min(labels.length - 1, at + PAGE));
$("seek").onsubmit = e => { e.preventDefault(); move(Number($("offset").value)); };
function spawnWorker(extra = "") {
  const url = URL.createObjectURL(new Blob([$("engine").textContent, "\n", extra], { type: "text/javascript" }));
  try { return new Worker(url); }
  finally { URL.revokeObjectURL(url); }
}

function boot() {
  loadSample("hello");
  try {
    engine = spawnWorker();
    engine.onmessage = handleMessage;
    engine.onerror = () => engineError();
    engine.postMessage({ action: "init", wasm: decode(wasm), bytes: decode(samples.hello),
      fontStream: decode(samples.fontStream), escapedFont: decode(samples.escapedFont), matrices: decode(samples.matrices),
      file: decode(samples.file), flate: decode(samples.flate) });
  } catch (err) { engineError(err.message); }
}
