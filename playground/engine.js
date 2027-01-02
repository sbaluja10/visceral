// Each race lane runs in its own worker. The lesson and inspector use Blood.
let api;
const reference = new Uint8Array(256).fill(3);
for (const b of [0, 9, 10, 12, 13, 32]) reference[b] = 1;
for (const b of [40, 41, 60, 62, 91, 93, 123, 125, 47, 37]) reference[b] = 2;

function checkEqual(actual, expected) {
  if (!actual.length || actual.length !== expected.length) throw new Error("Incomplete output.");
  for (let i = 0; i < actual.length; i++) {
    if (actual[i] !== expected[i]) throw new Error("Mismatch at byte " + i);
  }
}

// Independent JS reader for the same restricted grammar. Scan one complete
// token at a time and write the same one-byte marks as src/plain.blood.
const letters = new Uint8Array(256);
for (let i = 65; i <= 90; i++) letters[i] = letters[i + 32] = 1;
const digit = b => b >= 48 && b <= 57;
function scanJS(input, out, width) {
  let i = 0;
  for (let end = width; end <= input.length; end += width) {
    while (i < end) {
      const b = input[i];
      if (reference[b] === 1) { out[i++] = 32; continue; }
      if (b === 40) {
        out[i++] = 115; // s
        while (i < end && input[i] !== 41) {
          const c = input[i];
          if (c < 32 || c > 126 || c === 40 || c === 92) return false;
          out[i++] = 43;
        }
        if (i === end) return false;
        out[i++] = 43;
        continue;
      }
      if (b === 47) {
        out[i++] = 110; // n
        while (i < end && (letters[input[i]] || digit(input[i]))) out[i++] = 43;
      } else if (digit(b)) {
        out[i++] = 105; // i
        while (i < end && digit(input[i])) out[i++] = 43;
      } else if (letters[b]) {
        out[i++] = 119; // w
        while (i < end && letters[input[i]]) out[i++] = 43;
      } else return false;
      if (i < end && reference[input[i]] === 3) return false;
    }
  }
  return true;
}

function classifyJS(input, output) {
  for (let i = 0; i < input.length; i++) output[i] = reference[input[i]];
  return true;
}

function load(wasm) {
  api = new WebAssembly.Instance(new WebAssembly.Module(wasm)).exports;
  api.__wasm_call_ctors?.();
}

// One allocation for a batch. Both scans write every byte. Neither scanner
// allocates or grows memory during a call.
function buffers(bytes, copies, js, lesson = false) {
  const width = bytes.length, n = width * copies;
  if (!n) throw new Error("Provide at least one byte.");
  const size = n * (lesson ? 4 : 2);
  const p = js ? 0 : api.blood_alloc(size, 16) >>> 0;
  if (!js && !p) throw new Error("Couldn't allocate WebAssembly memory.");
  const memory = js ? new ArrayBuffer(size) : api.memory.buffer;
  const input = new Uint8Array(memory, p, n);
  const output = new Uint8Array(memory, p + n, n);
  for (let i = 0; i < n; i += width) input.set(bytes, i);
  return {
    input, output,
    scan: js ? () => scanJS(input, output, width) : () => api.tokenize(p, n, p + n, n, width) === n,
    resolveNumber: generation => api.resolveNumber(p, n, p + n, n, generation),
    assemble() {
      if (!lesson) throw new Error("Missing instruction buffer.");
      const length = api.assemble(p, n, p + n, n, p + 2 * n, 2 * n);
      if (!length || length > 2 * n) throw new Error("Invalid text instructions.");
      return new Uint8Array(api.memory.buffer, p + 2 * n, length).slice();
    },
    classify: js ? () => classifyJS(input, output) : () => api.classify(p, n, p + n, n) === n,
    // Only the inspector asks for a section, after copying the byte marks.
    // Wasm may grow memory while collecting rows, so refresh the view.
    section() {
      if (js || n < 28) return null;
      const count = api.xref(p, n, p + n, 28);
      if (!count) return null;
      const view = new DataView(api.memory.buffer, p + n, 28);
      const word = i => view.getUint32(i * 4, true);
      return { count, offset: word(0), dictionary: word(1), revisions: word(2), size: word(3),
        root: word(4), generation: word(5), address: word(6) };
    },
    name: start => api.read_name(p, n, p + n, n, start),
    readHex: start => api.readHex(p, n, p + n, n, start),
    release() { if (!js) api.blood_free(p, size); },
  };
}

// Resolve only the known fixture offsets. Blood validates both keywords,
// the encoded range and the decoded limit. Reacquire views after inflation.
function readStream(file, offset, flate, budget) {
  const size = 16 + file.length + budget;
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw new Error("Couldn't allocate stream memory.");
  try {
    const input = p + 16, output = input + file.length;
    new Uint8Array(api.memory.buffer, input, file.length).set(file);
    const count = api.read_stream(input, file.length, offset, flate, output, budget, p, 4);
    if (!count) throw new Error("Blood rejected the sample stream.");
    const [start, end, next, objectEnd] = new Uint32Array(api.memory.buffer, p, 4);
    return { start, end, next, objectEnd, decoded: new Uint8Array(api.memory.buffer, output, count).slice() };
  } finally { api.blood_free(p, size); }
}

function textIssue(status) {
  const message = [
      "", "Unsupported or malformed page instructions.", "Unsupported Type 0 encoding or missing Unicode mapping.",
      "Unsupported or unverified font encoding.", "Missing font resource.",
      "Page exceeds a text extraction limit.", "Couldn’t load this font or its ToUnicode map.",
      "Couldn’t assemble or map the text.", "Unsupported or malformed marked-content properties or ActualText.",
      "Recursive form XObject.", "Missing, malformed or unsupported XObject.",
      "Couldn’t decode a form XObject.",
    ][status];
  if (!message) throw Error("Invalid page text status.");
  return message;
}

// No token preview or source spans in document mode. Both full-text paths
// use this exact Blood export and report missing mappings independently.
function documentPage(raw, index) {
  const words = 4 + 1048576, size = 4 * words + raw.length;
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw Error("Cannot allocate the document reader.");
  try {
    const input = p + 4 * words;
    new Uint8Array(api.memory.buffer, input, raw.length).set(raw);
    const status = api.document_page(input, raw.length, index, p, words);
    const data = new Uint32Array(api.memory.buffer, p, words);
    const [count, issue, length, missed] = data;
    if (status) {
      const note = [
        "", "Unsupported or malformed PDF, or a document limit was reached.",
        "Encrypted files are unsupported.", "Unsupported cross-reference stream or hybrid file.",
        "Page unavailable or document exceeds 4,096 pages.", "External streams are unsupported.",
        "Decoded page or text exceeds the document limit.", "Too many streams or encoded bytes.",
        "Unsupported or malformed stream or filter.", "Cross-reference index exceeds the reader limit.",
        "Malformed or unsupported cross-reference index.", "Could not resolve a document object.",
        "Could not read the page tree.",
      ][status];
      return { count, note: note || "Cannot read the page." };
    }
    if (!count || count > 4096 || index >= count || length > words - 4) throw Error("Invalid page metadata.");
    if (issue) return { count, note: textIssue(issue) };
    const scalars = data.subarray(4, 4 + length);
    for (const c of scalars) {
      if (c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) throw Error("Invalid Unicode scalar.");
    }
    let value = "";
    for (let i = 0; i < length; i += 4096) value += String.fromCodePoint(...scalars.subarray(i, i + 4096));
    return { count, value, missed };
  } finally { api.blood_free(p, size); }
}

// Called only in a disposable worker. The page inspector never loads pdf-lib.
// The bridge returns Unicode scalars, never a byte string for JS to decode.
// Records from one string share a source range. Group adjacent like outcomes.
function inspectedText(words, length) {
  const [status, count, records] = words;
  if (status) return { message: textIssue(status) };
  if (count > 32768 || records > 16384 + 4096) throw Error("Invalid page text size.");
  const scalars = words.subarray(3, 3 + count);
  for (const value of scalars) {
    if (value > 0x10ffff || (value >= 0xd800 && value <= 0xdfff)) throw Error("Invalid Unicode scalar.");
  }
  const labels = ["", "ToUnicode", "WinAnsi", "Missing map", "Outside codespace", "Unmapped", "Adjustment", "Empty string",
    "ActualText", "Covered by ActualText", "Identity-H · ToUnicode", "Type 1 Differences", "StandardEncoding", "MacRoman", "ToUnicode · repaired codespace", "Type 1 program",
    "ActualText · property name", "Type 3 Differences", "Type1C-confirmed WinAnsi",
    "ToUnicode gap · WinAnsi", "ToUnicode gap · MacRoman", "ToUnicode gap · Type 1 Differences",
    "Adobe-GB1", "Adobe-Japan1", "Identity-V · ToUnicode", "90ms-RKSJ-H · ToUnicode", "90pv-RKSJ-H · ToUnicode",
    "ToUnicode gap · Type 1 program",
    "Symbol", "ZapfDingbats", "TrueType Differences", "ToUnicode gap · TrueType Differences", "Adobe-CNS1", "Adobe-Korea1", "CIDFontType0C"];
  const ordinary = [], marked = [];
  let missed = 0, replacements = 0, cursor = 0, groups = 0, last;
  for (let i = 0, at = 3 + count; i < records; i++, at += 4) {
    const [start, end, next, outcome] = words.subarray(at, at + 4);
    const label = labels[outcome];
    const replacement = outcome === 8 || outcome === 16;
    const emits = outcome === 1 || outcome === 2 || replacement || (outcome >= 17 && outcome < labels.length) || (outcome >= 10 && outcome <= 15);
    if (!label || start >= end || end > length || next < cursor || next > count || (!emits && next !== cursor))
      throw Error("Invalid page text range.");
    if (outcome >= 3 && outcome <= 5) missed++;
    if (replacement) replacements++;
    if (last && last.start === start && last.end === end && last.label === label) last.to = next;
    else {
      last = { start, end, label, from: cursor, to: next, order: groups };
      groups++;
      const bucket = replacement || outcome === 9 ? marked : ordinary;
      if (bucket.length < 128) bucket.push(last);
    }
    cursor = next;
  }
  if (cursor !== count) throw Error("Incomplete page text.");
  let value = "";
  for (let i = 0; i < count; i += 4096) value += String.fromCodePoint(...scalars.subarray(i, i + 4096));
  // Prioritize replacements, then restore execution order across excluded clips and form returns.
  const links = ordinary.slice(0, 128 - marked.length).concat(marked).sort((a, b) => a.order - b.order);
  return { value, count, missed, replacements, links, groups };
}

function inspectPageBytes({ raw, allowCompactObjectZero, allowWideSimpleCodespace, flateEol,
    allowMissingDescriptorType, allowStandardType1, allowConfirmedWinAnsi, allowToUnicodeGaps,
    allowPstricksBullet, allowAdobeCid, allowStandardSymbolic, allowGlyphSequences, allowLinearized,
    allowLinearizedRowStart, allowTs1, allowEcTypewriter, allowPathRecovery, allowHybrid }, index, textOnly = false) {
  const header = 6 + 6 * 64 + 1, words = header + 3 + 32768 + 4 * (16384 + 4096), capacity = 1024 * 1024;
  const size = words * 4 + capacity + raw.length;
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw Error("Cannot allocate the page reader.");
  try {
    const output = p + words * 4, input = output + capacity;
    new Uint8Array(api.memory.buffer, input, raw.length).set(raw);
    const status = api.inspect_page(input, raw.length, index, p, words, output, capacity,
      allowCompactObjectZero === true ? 1 : 0, allowWideSimpleCodespace === true ? 1 : 0,
      flateEol === "lines" ? 1 : flateEol === "all" ? 2 : flateEol === "lf-before-eol" ? 3 : 0,
      allowMissingDescriptorType === true ? 1 : 0,
      allowStandardType1 === true ? 1 : 0,
      allowConfirmedWinAnsi === true ? 1 : 0, allowToUnicodeGaps === true ? 1 : 0, allowPstricksBullet === true ? 1 : 0, allowAdobeCid === true ? 1 : 0, allowStandardSymbolic === true ? 1 : 0, allowGlyphSequences === true ? 1 : 0,
      allowLinearized === true ? 1 : 0, allowLinearizedRowStart === true ? 1 : 0, allowTs1 === true ? 1 : 0, allowEcTypewriter === true ? 1 : 0, allowPathRecovery === true ? 1 : 0, allowHybrid === true ? 1 : 0);
    // Opening and decoding can grow memory. Read both views afterwards.
    const info = new Uint32Array(api.memory.buffer, p, words);
    const [count, object, generation, length, parts, zeroGeneration] = info;
    if (count > 4096) throw Error("Invalid page count.");
    if (status) {
      const note = [
        "", "Unsupported or malformed PDF, or a document limit was reached.",
        "Encrypted files are unsupported.", "Unsupported cross-reference stream or hybrid file.",
        "Page unavailable.", "External streams are unsupported.",
        "Decoding exceeds 1 MiB.", "Page exceeds 64 streams or 8 MiB of encoded data.",
        "Unsupported or malformed stream or filter.",
      ][status];
      return { count, note: note || "Cannot read the page." };
    }
    const contents = info[header - 1];
    if (index >= count || !object || length > capacity || parts > 64 || contents > parts)
      throw Error("Invalid page metadata.");
    // Blood validates the index type, offset widths and free links. An
    // initial stream can also carry generation zero without linearization.
    const compactHead = allowCompactObjectZero === true &&
      (zeroGeneration === 255 || zeroGeneration === 0);
    if (zeroGeneration !== 65535 && !compactHead)
      throw Error("Invalid generation for object zero.");
    const sources = [];
    let cursor = 0;
    for (let i = 0; i < parts; i++) {
      const [id, gen, from, to, start, end] = info.subarray(6 + 6 * i, 12 + 6 * i);
      if (!id || from > to || to > raw.length || start !== cursor || start > end || end > length)
        throw Error("Invalid stream range.");
      sources.push({ id, gen, from, to, start, end, form: i >= contents });
      cursor = end;
    }
    if (cursor !== length) throw Error("Incomplete stream ranges.");
    const text = inspectedText(info.subarray(header), length);
    if (textOnly) return { count, note: text.message, value: text.value, missed: text.missed };
    const bytes = new Uint8Array(api.memory.buffer, output, length).slice();
    // Each form has an independent EOF. Only /Contents is one token stream.
    const end = contents ? sources[contents - 1].end : 0;
    return { count, object, generation, zeroGeneration, sources, bytes, text, preview: tokenPreview(bytes.subarray(0, end)) };
  } finally { api.blood_free(p, size); }
}

function tokenPreview(bytes) {
  const capacity = 2 + 3 * 128;
  const size = 4 * capacity + bytes.length;
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw new Error("Cannot allocate token preview.");
  try {
    const input = p + 4 * capacity;
    new Uint8Array(api.memory.buffer, input, bytes.length).set(bytes);
    const used = api.contentSpans(input, bytes.length, p, capacity);
    if (used < 2 || used > capacity || (used - 2) % 3) throw new Error("Invalid token preview.");
    const output = new Uint32Array(api.memory.buffer, p, used);
    const [status, stop] = output;
    if (status > 2 || stop > bytes.length || (!status && stop !== bytes.length) ||
        (status === 1 && (stop === bytes.length || used !== capacity)))
      throw new Error("Invalid token boundary.");
    return { status, stop, spans: output.slice(2) };
  } finally { api.blood_free(p, size); }
}

function contentSpans(bytes, sample) {
  if (sample === "signed") {
    const preview = tokenPreview(bytes);
    if (preview.status || !preview.spans.length) throw new Error("Incomplete content tokens.");
    return preview.spans;
  }
  const n = bytes.length, p = api.blood_alloc(4 * n, 16) >>> 0;
  if (!p) throw new Error("Could not allocate the token lesson.");
  try {
    new Uint8Array(api.memory.buffer, p, n).set(bytes);
    if (sample === "marked") {
      const size = api.markedSpans(p, n, p + n, 3 * n);
      if (size < 12 || size > 3 * n) throw new Error("Invalid marked content example.");
      return new Uint8Array(api.memory.buffer, p + n, size).slice();
    }
    const extended = sample === "extended";
    const size = api.groupSpans(p, n, p + n, 3 * n, extended);
    if (!size || size % 3 || size > 3 * n)
      throw new Error(extended ? "Invalid or unsupported extended instructions." : "Invalid text instructions.");
    return new Uint8Array(api.memory.buffer, p + n, size).slice();
  } finally {
    api.blood_free(p, 4 * n);
  }
}

function read(bytes, lesson = false) {
  const batch = buffers(bytes, 1, false, lesson);
  try {
    if (!(lesson ? batch.scan() : batch.classify())) throw new Error("Unsupported input.");
    const marks = batch.output.slice();
    if (!lesson) return marks;
    return { marks, offsets: batch.assemble() };
  } finally {
    batch.release();
  }
}

// The output buffer is as large as the source, so a valid opener can
// only fail if the string is unfinished. Copy the preview before release.
function readLiteral(bytes, start) {
  if (bytes[start] !== 40) throw new Error("Select an opening parenthesis.");
  const batch = buffers(bytes, 1, false);
  try {
    const n = bytes.length;
    const packed = api.literal(batch.input.byteOffset, n, batch.output.byteOffset, n, start);
    if (!packed) return null;
    const end = Number(packed >> 32n), written = Number(packed & 0xffffffffn);
    if (end > n || end < start + 2 || bytes[end - 1] !== 41 || written > end - start - 2)
      throw new Error("Invalid literal bounds.");
    return { end, written, preview: batch.output.slice(0, Math.min(48, written)) };
  } finally {
    batch.release();
  }
}

// Only the lesson invokes the name reader. Keep both spellings out of the race.
function readName(bytes, start) {
  const batch = buffers(bytes, 1, false);
  try {
    const span = batch.name(start);
    const end = Number(span >> 32n), written = Number(span & 0xffffffffn);
    if (start < 0 || end <= start || end > bytes.length || written > end - start - 1) {
      throw new Error("Invalid sample name.");
    }
    return { start, end, value: batch.output.slice(0, written) };
  } finally {
    batch.release();
  }
}

// A single ASCII85 stage produces at most four bytes per input byte.
// The chain bridge owns its bounded output and exports only a preview.
function readAscii85(bytes, { chain, png }) {
  const n = bytes.length;
  if (!n || n > 16384) throw new Error("ASCII85 input outside the editor limit.");
  const capacity = chain ? 32 : n * 4;
  const p = api.blood_alloc(n + capacity, 16) >>> 0;
  if (!p) throw new Error("Could not allocate ASCII85 buffers.");
  try {
    new Uint8Array(api.memory.buffer, p, n).set(bytes);
    const size = chain
      ? api.filter_chain(p, n, p + n, capacity, png ? 1 : 0)
      : api.ascii85(p, n, p + n, capacity);
    if (size < 0) return chain ? { chainError: true } : { rejected: -size };
    return { size, preview: new Uint8Array(api.memory.buffer, p + n, Math.min(size, 32)).slice() };
  } finally {
    api.blood_free(p, n + capacity);
  }
}

function objectTree(bytes) {
  const n = bytes.length, capacity = 2048;
  if (n > 255) return "";
  const p = api.blood_alloc(n + capacity, 16) >>> 0;
  if (!p) return "";
  try {
    new Uint8Array(api.memory.buffer, p, n).set(bytes);
    const size = api.inspect_object(p, n, p + n, capacity);
    return new TextDecoder().decode(new Uint8Array(api.memory.buffer, p + n, size));
  } finally {
    api.blood_free(p, n + capacity);
  }
}

// Fixed lesson ABI. Five rows of seven u32s followed by the content stream.
// Build a fresh view after extraction because allocating can grow memory.
function extractSample(stream) {
  const size = 140 + stream.length;
  const p = api.blood_alloc(size, 16) >>> 0;
  if (!p) throw new Error("Couldn't allocate the extraction sample.");
  try {
    new Uint8Array(api.memory.buffer, p + 140, stream.length).set(stream);
    if (api.extract_sample(p + 140, stream.length, p, 35) !== 5) throw new Error("Incomplete extraction.");
    return new Uint32Array(api.memory.buffer, p, 35).slice();
  } finally {
    api.blood_free(p, size);
  }
}

const now = () => performance.timeOrigin + performance.now();
let runner, expected, copies, run;

function prepare(data) {
  if (data.wasm) load(data.wasm);
  copies = data.copies;
  runner = buffers(data.bytes, copies, !data.wasm);
  run = data.marks ? runner.scan : runner.classify;
  expected = new Uint8Array(runner.output.length);
  const marks = data.marks || data.bytes.map(b => reference[b]);
  for (let i = 0; i < expected.length; i += marks.length) expected.set(marks, i);
  const warm = now() + 60;
  do {
    if (!run()) throw new Error("Reader rejected this input.");
  } while (now() < warm);
  checkEqual(runner.output, expected);
  self.postMessage({ action: "ready" });
}

function race(start, deadline) {
  if (now() - start > 50) throw new Error("Missed the shared start. Try again in an active tab.");
  let count = 0, next = start + 75;
  for (;;) {
    if (!run()) throw new Error("Incomplete scan.");
    const stamp = now();
    const done = stamp >= deadline;
    if (!done) count += copies;
    if (stamp < next && !done) continue;
    checkEqual(runner.output, expected);
    const marks = runner.output.slice(0, Math.min(96, expected.length / copies));
    self.postMessage({ action: "progress", count, marks, done, stamp: Math.min(stamp, deadline) });
    if (done) { runner.release(); return; }
    next = stamp + 75;
  }
}

// One document per disposable worker. Wait for the UI before reading the
// next page so decoded pages cannot accumulate in the message queue.
let documentInput;
self.onmessage = async ({ data }) => {
  const { id, action, bytes } = data;
  try {
    if (action === "init") {
      load(data.wasm);
      checkEqual(read(Uint8Array.from({ length: 256 }, (_, i) => i)), reference);
      const plain = readStream(data.file, 347, 0, bytes.length);
      const flate = readStream(data.flate, 347, 1, bytes.length);
      checkEqual(plain.decoded, bytes);
      checkEqual(flate.decoded, plain.decoded);
      const { marks, offsets } = read(flate.decoded, true);
      const other = new Uint8Array(bytes.length);
      if (!scanJS(bytes, other, bytes.length)) throw new Error("Reference rejected the example.");
      checkEqual(marks, other);
      const greeting = readLiteral(flate.decoded, marks.indexOf(115)); // First 's' mark.
      const font = readName(flate.decoded, marks.indexOf(110)); // First 'n' mark.
      const escaped = readName(data.escapedFont, 0);
      checkEqual(font.value, escaped.value);
      self.postMessage({ action, marks, offsets, classes: read(flate.decoded),
        plain, flate, greeting, matrices: read(data.matrices, true), fonts: [font, escaped], rows: extractSample(data.fontStream) });
    } else if (action === "documentPage") {
      if (data.index === 0) {
        load(data.wasm);
        documentInput = data;
      }
      self.postMessage(documentInput.usePageSettings
        ? inspectPageBytes(documentInput, data.index, true) : documentPage(documentInput.raw, data.index));
    } else if (action === "inspect") {
      load(data.wasm);
      const page = inspectPageBytes(data, data.index);
      self.postMessage(page, page.bytes ? [page.bytes.buffer, page.preview.spans.buffer] : []);
    } else if (action === "literal") {
      self.postMessage({ action, id, start: data.start, result: readLiteral(bytes, data.start) });
    } else if (action === "hexString") {
      const batch = buffers(bytes, 1, false);
      try {
        const code = batch.readHex(data.start);
        const end = code >>> 16;
        const decoded = end ? batch.output.slice(0, code & 0xffff) : null;
        self.postMessage({ action, id, start: data.start, end, decoded, code });
      } finally { batch.release(); }
    } else if (action === "resolve") {
      const batch = buffers(bytes, 1, false);
      try {
        const status = batch.resolveNumber(data.generation);
        self.postMessage({ action, status, span: batch.output.slice(0, 4) });
      } finally {
        batch.release();
      }
    } else if (action === "prepare") {
      prepare(data);
    } else if (action === "go") {
      const wait = data.start - now();
      if (wait > 2) await new Promise(resolve => setTimeout(resolve, wait - 2));
      while (now() < data.start) { /* Shared clock across workers. */ }
      race(data.start, data.deadline);
    } else {
      const batch = buffers(bytes, 1, false);
      try {
        if (!batch.classify()) throw new Error("Incomplete classification.");
        const result = batch.output.slice();
        const spans = data.content ? contentSpans(bytes, data.content) : null;
        const section = data.decodedPage ? null : batch.section();
        const ascii85 = data.ascii85 ? readAscii85(bytes, data) : null;
        const tree = data.objects ? objectTree(bytes) : null;
        self.postMessage({ action, id, result, spans, section, ascii85, tree }, [result.buffer]);
      } finally { batch.release(); }
    }
  } catch (error) {
    self.postMessage({ action, id, start: data.start, error: error.message });
  }
};
