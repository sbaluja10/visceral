"use strict";
const $ = id => document.getElementById(id);
const decode = encoded => Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
const hexByte = b => b.toString(16).padStart(2, "0").toUpperCase();
const encoder = new TextEncoder();
const names = ["", "Whitespace", "Delimiter", "Regular"];
const views = {
  explore: ["Byte explorer", "Each square is one byte. Select one to see how Visceral reads it."],
  replay: ["Byte replay", "Step through raw bytes in order. Each move reveals one classification."],
  race: ["Byte race", "Compare classification speed on this device. Full PDF parsing is outside this test."],
};
const descriptions = {
  0: ["NUL", "Null byte", "PDF treats byte zero as whitespace, even though some languages use it to end a string."],
  9: ["TAB", "Horizontal tab", "A tab separates tokens in outer PDF syntax."],
  10: ["LF", "Line feed", "A line feed is whitespace. It can also mark the end of a line."],
  11: ["VT", "Vertical tab", "PDF leaves vertical tab out of its six whitespace bytes. It counts as regular."],
  12: ["FF", "Form feed", "Form feed is one of the six PDF whitespace bytes."],
  13: ["CR", "Carriage return", "CR is whitespace. A later tokenizer can pair it with LF as a single line ending."],
  32: ["␣", "Space", "In outer syntax a space separates tokens. Inside a literal string it can be data."],
  37: ["%", "Percent sign", "In outer syntax this starts a comment. In a literal string it can be part of the text."],
  40: ["(", "Opening parenthesis", "This delimiter can open a literal string. Matching its closing parenthesis is a later step."],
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
const FILE_LIMIT = 8 * 1024 * 1024;
const EDIT_LIMIT = 16 * 1024;
let mode = "explore", format = "text", at = 0, timer;
let bytes = new Uint8Array(), labels = new Uint8Array();
let revision = 0, reading = 0, engine, ready = false, busy = false, result, failure;
const editor = $("source");
const highlight = $("highlight");
let ranges = [];

function error(message) {
  message = failure || message;
  $("error").textContent = message;
  $("error").hidden = !message;
}

function pause() {
  clearTimeout(timer);
  timer = undefined;
  $("play").textContent = at === labels.length - 1 ? "Restart" : "Play";
}

function paintRace() {
  $("start").disabled = busy || !labels.length;
  $("start").textContent = busy ? "Measuring…" : result ? "Run again" : "Run comparison";
  for (const [i, name] of ["blood", "js"].entries()) {
    $(name + "Rate").textContent = result ? result.median[i].toFixed(1) : "—";
    $(name + "Bar").style.width = result ? (100 * result.median[i] / Math.max(...result.median)) + "%" : "0";
  }
  $("verdict").textContent = result
    ? "Outputs match. Each pass classified " + result.size.toLocaleString() + " bytes (" +
       result.copies.toLocaleString() + " × your input). Higher MB/s means more bytes per second."
    : busy ? "Checking outputs and timing nine rounds…" : "Runs locally in a Web Worker.";
}

function paint(focus = false) {
  const size = labels.length;
  const replay = mode === "replay";
  const page = Math.floor(at / PAGE) * PAGE;
  $("length").textContent = size.toLocaleString() + (size === 1 ? " byte" : " bytes");
  $("detail").hidden = !size;
  $("noByte").hidden = $("empty").hidden = !!size;
  $("prev").disabled = !size || at === 0;
  $("next").disabled = !size || at === size - 1;
  $("pages").hidden = size <= PAGE;
  $("backPage").disabled = !page;
  $("nextPage").disabled = page + PAGE >= size;
  $("offset").max = $("scrub").max = Math.max(0, size - 1);
  $("scrub").disabled = $("play").disabled = size < 2;
  $("progress").textContent = (size ? at + 1 : 0) + " / " + size;
  $("offset").value = $("scrub").value = at;
  if (!timer) pause();
  const cells = document.createDocumentFragment();
  for (let i = page; i < Math.min(page + PAGE, size); i++) {
    const button = document.createElement("button");
    const value = bytes[i];
    const glyph = describe(value)[0];
    const label = replay && i > at ? "Unseen" : names[labels[i]];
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
  highlight.replaceChildren();
  if (!size) return;
  const b = bytes[at], label = names[labels[at]];
  if (!$("editor").hidden && mode !== "race") markSource(label);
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
  pause();
  at = Math.max(0, Math.min(index, labels.length - 1));
  paint(focus);
}

function invalidate() {
  pause();
  revision++;
  at = 0;
  labels = new Uint8Array();
  busy = false;
  result = undefined;
  for (const name of names.slice(1)) $(name.toLowerCase()).textContent = "0";
  paint();
  paintRace();
}

function classify(input, index = 0) {
  invalidate();
  error("");
  bytes = input;
  if (!bytes.length) return;
  at = Math.min(index, bytes.length - 1);
  if (ready) engine.postMessage({ id: revision, action: "classify", bytes });
}

function handleMessage({ data }) {
  if (data.action === "init") {
    if (data.error) return engineError(data.error);
    ready = true;
    $("status").textContent = "Wasm ready";
    $("status").className = "status ok";
    if (bytes.length) engine.postMessage({ id: revision, action: "classify", bytes });
    return;
  }
  if (data.id !== revision) return;
  if (data.error) {
    busy = false;
    paintRace();
    error(data.error);
    return;
  }
  if (data.action === "race") {
    result = data.result;
    busy = false;
  } else {
    labels = data.result;
    const counts = [0, 0, 0, 0];
    for (const label of labels) counts[label]++;
    for (let i = 1; i < 4; i++) $(names[i].toLowerCase()).textContent = counts[i].toLocaleString();
    paint();
  }
  paintRace();
}

function engineError(message) {
  ready = false;
  failure = message || "Cannot start the worker. Enable JavaScript, WebAssembly and local workers.";
  invalidate();
  $("status").textContent = "Wasm unavailable";
  $("status").className = "status";
  error(failure);
}

function show(modeName) {
  pause();
  mode = modeName;
  document.querySelectorAll("[data-view]").forEach(button => {
    button.setAttribute("aria-pressed", String(button.dataset.view === mode));
  });
  [$("title").textContent, $("subtitle").textContent] = views[mode];
  const race = mode === "race";
  document.querySelector(".layout").classList.toggle("racing", race);
  $("race").hidden = $("method").hidden = !race;
  $("map").hidden = $("inspector").hidden = race;
  $("transport").hidden = mode !== "replay";
  if (mode === "replay") at = 0;
  paint();
  paintRace();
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

function loadSample(id) {
  reading++;
  const sample = decode(samples[id]);
  $("examples").value = id;
  $("editor").hidden = document.querySelector(".switch").hidden = false;
  $("file").hidden = true;
  setEditor(sample, canEditText(sample) && id !== "file" ? "text" : "hex");
  classify(sample, id === "hello" && mode !== "replay" ? 3 : 0);
}

async function openFile(file) {
  if (!file) return;
  const token = ++reading;
  if (file.size > FILE_LIMIT || !file.size) return error("Choose a non-empty file up to 8 MiB. The current input is unchanged.");
  try {
    const raw = new Uint8Array(await file.arrayBuffer());
    if (token !== reading) return;
    $("editor").hidden = $("sourceNote").hidden = document.querySelector(".switch").hidden = true;
    $("file").hidden = false;
    $("examples").value = "custom";
    $("filename").textContent = file.name;
    $("filesize").textContent = raw.length.toLocaleString() + " bytes · Raw file, including headers and compressed data. No decoding or tokenization.";
    classify(raw);
  } catch {
    if (token === reading) error("Couldn't read that file.");
  }
}

document.querySelectorAll("[data-view]").forEach(b => b.onclick = () => show(b.dataset.view));
$("examples").onchange = e => loadSample(e.target.value);
$("open").onclick = () => $("upload").click();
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
  openFile(e.dataTransfer.files[0]);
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
$("scrub").oninput = e => move(Number(e.target.value));
$("play").onclick = () => {
  if (timer) return pause();
  if (at >= labels.length - 1) at = 0;
  function tick() {
    timer = undefined;
    if (at >= labels.length - 1) { paint(); return; }
    timer = setTimeout(() => { at++; tick(); }, Number($("speed").value));
    $("play").textContent = "Pause";
    paint();
  }
  tick();
};
$("start").onclick = () => {
  if (!ready || busy || !labels.length) return;
  result = undefined;
  busy = true;
  error("");
  paintRace();
  engine.postMessage({ id: revision, action: "race", bytes });
};

loadSample("hello");
try {
  const url = URL.createObjectURL(new Blob([$("engine").textContent], { type: "text/javascript" }));
  engine = new Worker(url);
  URL.revokeObjectURL(url);
  engine.onmessage = handleMessage;
  engine.onerror = () => engineError();
  engine.postMessage({ action: "init", wasm: decode(wasm) });
} catch (err) { engineError(err.message); }
