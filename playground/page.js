// Runs only in a disposable worker, with pdf-lib and the two scanners.
// Document lookup and decompression never contribute to either score.
const pageLimit = 1024 * 1024;
async function firstPage(raw) {
  const { PDFDocument, PDFArray, PDFName, PDFNumber, PDFRawStream } = PDFLib;
  const pdf = await PDFDocument.load(raw, { updateMetadata: false, throwOnInvalidObject: true });
  const contents = pdf.getPage(0).node.Contents();
  const parts = contents instanceof PDFArray ? contents.asArray() : [contents];
  if (parts.length > 64) return null;
  const result = new Uint8Array(pageLimit);
  let size = 0;
  for (const ref of parts) {
    const stream = pdf.context.lookup(ref, PDFRawStream);
    // ISO 32000-1 §7.3.8. With /F the embedded stream must be ignored.
    // Never resolve an external file in the playground.
    if (stream.dict.lookup(PDFName.of("F"))) return null;
    // pdf-lib can locate endstream heuristically for an indirect /Length,
    // dropping a final data byte. Verify the encoded extent before decoding.
    const length = stream.dict.lookup(PDFName.of("Length"));
    const encoded = stream.getContents();
    if (!(length instanceof PDFNumber) || length.asNumber() !== encoded.byteLength) return null;
    let filter = stream.dict.lookup(PDFName.of("Filter"));
    if (filter instanceof PDFArray && filter.size() === 1) filter = filter.lookup(0);
    let data = new Blob([encoded]).stream();
    if (filter) {
      if (filter !== PDFName.of("FlateDecode") || stream.dict.lookup(PDFName.of("DecodeParms"))) return null;
      data = data.pipeThrough(new DecompressionStream("deflate"));
    }
    // A /Contents array represents one concatenation. Never add separators,
    // trim whitespace or time only the prefix of an oversized page.
    const reader = data.getReader();
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      if (size + value.length > pageLimit) {
        await reader.cancel();
        return null;
      }
      result.set(value, size);
      size += value.length;
    }
  }
  return size ? result.slice(0, size) : null;
}

// Only the fixed lesson uses these two string spans. Supply the strings
// separately so the actual array and number readers run in Blood.
function tjSample(input, wasm) {
  const events = [];
  const context = PDFLib.PDFContext.create();
  for (const [start, end] of [[1, 4], [10, 14]]) {
    const parser = PDFLib.PDFObjectParser.forBytes(input.slice(start, end), context);
    const value = parser.parseObject().asBytes();
    if (value.length !== 1 || parser.bytes.offset() !== end - start) throw Error("Unexpected string.");
    events.push(start, end, value[0]);
  }
  load(wasm);
  const capacity = 256;
  const p = api.blood_alloc(input.length + events.length + capacity, 16) >>> 0;
  if (!p) throw Error("Cannot allocate sample.");
  const strings = p + input.length, output = strings + events.length;
  const memory = new Uint8Array(api.memory.buffer);
  memory.set(input, p);
  memory.set(events, strings);
  const length = api.tj_sample(p, input.length, strings, events.length, output, capacity);
  if (!length || length > capacity) throw Error("Invalid array.");
  const result = new Uint8Array(api.memory.buffer, output, length);
  return JSON.parse(new TextDecoder().decode(result));
}

self.onmessage = async ({ data }) => {
  if (data.action === "tj") {
    try { self.postMessage({ rows: tjSample(data.input, data.wasm) }); }
    catch { self.postMessage({ error: "Cannot assemble the TJ example." }); }
    return;
  }
  let bytes;
  try {
    bytes = await firstPage(data.raw);
  } catch {
    // Unreadable, encrypted or unsupported PDFs still have raw bytes.
  }
  if (!bytes) return self.postMessage({ note: "Couldn’t decode page 1 within the playground limits." });
  try {
    load(data.wasm);
    if (data.action === "inspect") {
      const preview = tokenPreview(bytes);
      return self.postMessage({ bytes, preview }, [bytes.buffer, preview.spans.buffer]);
    }
    const batch = buffers(bytes, 1, false);
    const marks = new Uint8Array(bytes.length);
    const accepted = batch.scan();
    if (accepted !== scanJS(bytes, marks, bytes.length)) throw Error("Tokenizers disagree on page 1.");
    if (!accepted) return self.postMessage({ note: "Page 1 uses syntax outside the simple tokenizer." });
    checkEqual(batch.output, marks);
    let total = 0;
    for (const mark of marks) if (mark !== 32 && mark !== 43) total++;
    if (!total) return self.postMessage({ note: "Page 1 has no tokens." });
    self.postMessage({ bytes, marks, total }, [bytes.buffer, marks.buffer]);
  } catch (error) {
    self.postMessage({ error: error.message });
  }
};
