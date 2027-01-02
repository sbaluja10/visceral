const duration = 5000;
const DOCUMENT_FILE_LIMIT = 32 * 1024 * 1024;
const lanes = [
  { id: "blood", title: "Visceral", language: "Blood · Wasm" },
  { id: "js", title: "JS reference", language: "JavaScript" },
];
let raceRunning = false, raceStart, watchdog;

// Keep the walkthrough, byte editor and race inputs independent.
let raceInput, customFile, pending;

function setRaceInput(input, note) {
  stopRace();
  raceInput = input;
  $("textMode").setAttribute("aria-pressed", String(textMode));
  $("scanMode").setAttribute("aria-pressed", String(!textMode));
  $("scanTiming").hidden = $("scanPlot").hidden = textMode;
  $("textTiming").hidden = !textMode;
  const width = input.bytes.length;
  input.copies = Math.max(1, Math.min(512, Math.floor(32768 / width)));
  $("raceName").textContent = customFile ? customFile.name : "hello.pdf";
  $("workload").textContent = (input.marks ? "Page 1 · " + input.total.toLocaleString() + (input.total === 1 ? " token" : " tokens") :
    "Whole file · byte classes") + " · " + width.toLocaleString() + " bytes";
  if (textMode) {
    $("workload").textContent = "Full PDF text · " + (customFile?.raw.length || decode(samples.file).length).toLocaleString() + " bytes";
    note = customFile ? "Both readers extract every page once. Select Extract entire PDF to download Visceral’s text." :
      "Choose or drop a PDF up to 32 MiB to compare text and times on every page. Your file stays on this device.";
  }
  if (mode === "race") $("scope").textContent = $("workload").textContent;
  $("pickMode").hidden = textMode || !customFile?.page;
  $("whole").setAttribute("aria-pressed", String(!input.marks));
  $("pageTokens").setAttribute("aria-pressed", String(!!input.marks));
  $("useSample").hidden = !customFile;
  $("extractRace").hidden = !customFile;
  $("inspectRace").hidden = !customFile || customFile.raw.length > FILE_LIMIT;
  $("raceNote").textContent = note;
  $("method").textContent = (input.marks ? "Each copy is the decoded content of page 1." :
    "Each copy includes every original byte, including headers and compressed data.") +
    " One batch contains " + input.copies + (input.copies === 1 ? " copy." : " copies.");
  if (textMode) $("method").textContent = "";
  $("verdict").textContent = "Ready to race";
  $("start").textContent = "Start race";
  $("start").disabled = !!failure;
  resetScores();
}

function useSample() {
  customFile = null;
  setRaceInput({ bytes: stream, marks: tokenMarks, total: tokens.length },
    "Choose or drop a PDF up to 8 MiB. Select Full PDF text to race both readers on every page. Your file stays on this device.");
}

function selectInput(page) {
  const note = page ? "Both readers tokenize the decoded instructions on the first page." :
    (customFile.note || "") + " Both readers classify every byte of the original file.";
  setRaceInput(page ? customFile.page : { bytes: customFile.raw },
    note.trim() + " Select Full PDF text to time extraction on every page.");
  toggleRace();
}

function fileError(message) {
  useSample();
  error(message);
}

async function compareFile(file) {
  if (!file || !ready) return;
  show("race");
  error("");
  const limit = textMode ? DOCUMENT_FILE_LIMIT : FILE_LIMIT;
  if (!file.size || file.size > limit) return fileError(`Choose a non-empty PDF up to ${limit >> 20} MiB.`);
  useSample();
  const job = pending = { file };
  raceRunning = true;
  $("start").textContent = "Stop";
  $("raceName").textContent = file.name;
  $("workload").textContent = $("scope").textContent = file.size.toLocaleString() + " bytes";
  $("raceNote").textContent = textMode ? "Reading this file on your device…" : "Checking page 1 on this device…";
  $("verdict").textContent = "Reading PDF…";
  $("lanes").replaceChildren();
  $("method").textContent = "";
  try {
    const raw = new Uint8Array(await file.arrayBuffer());
    if (pending !== job) return;
    if (!new TextDecoder().decode(raw.subarray(0, 1024)).includes("%PDF-")) {
      return fileError("No PDF header found. Choose a PDF file.");
    }
    if (textMode) {
      customFile = { name: file.name, raw, unprepared: true };
      return selectInput(false);
    }
    const worker = job.worker = spawnWorker($("pdf").textContent);
    function finish(data) {
      if (pending !== job) return;
      if (data.error) return fileError(data.error + " No result.");
      customFile = { name: file.name, raw, page: data.bytes ? data : null, note: data.note };
      selectInput(!!customFile.page);
    }
    worker.onmessage = e => finish(e.data);
    worker.onerror = () => finish({ error: "Couldn’t start the page reader." });
    watchdog = setTimeout(() => finish({ note: "Page 1 took too long to decode." }), 5000);
    worker.postMessage({ raw, wasm: decode(wasm) });
  } catch {
    if (pending === job) fileError("Couldn’t read that PDF.");
  }
}

$("raceUpload").onchange = e => { compareFile(e.target.files[0]); e.target.value = ""; };
$("choose").onclick = $("compare").onclick = () => $("raceUpload").click();
$("raceFile").onclick = () => compareFile(new File([inspectedFile.raw], inspectedFile.name));
function inspectRace(action) {
  if (!ready || !customFile) return;
  show("explore");
  inspectFile(customFile.name, customFile.raw);
  action();
}
$("inspectRace").onclick = () => inspectRace(inspectPage);
$("extractRace").onclick = () => inspectRace(extractDocument);
$("useSample").onclick = useSample;
$("whole").onclick = () => selectInput(false);
$("pageTokens").onclick = () => selectInput(true);

function resetScores() {
  $("lanes").replaceChildren();
  $("textResults").hidden = true;
  $("resultPage").replaceChildren();
  $("matchStatus").textContent = "";
  for (const lane of lanes) lane.result = null;
  if (textMode) return resetTextScores();
  $("clock").textContent = "5.0s";
  $("scale").textContent = "5 seconds";
  $("raceTime").style.width = "0%";
  for (const lane of lanes) {
    lane.points = [[0, 0]];
    lane.done = false;
    lane.count = 0;
    $(lane.id + "Path").setAttribute("points", "");
    const slot = element("div", "lane " + lane.id, "");
    const title = element("div", "laneName", "");
    title.append(element("h2", "", lane.title), element("span", "", lane.language));
    lane.copies = element("strong", "copies", "0");
    lane.total = element("div", "tokenTotal", raceInput.marks ? "0 tokens" : "0 bytes");
    lane.batch = element("div", "batch", "Input preview");
    lane.trace = element("div", "trace", "");
    const preview = raceInput.bytes.subarray(0, 64);
    lane.trace.append(element("code", "", raceInput.marks ?
      new TextDecoder().decode(preview).replace(/\s/g, " ") : Array.from(preview.subarray(0, 16), hexByte).join(" ")));
    slot.append(title, lane.copies, lane.total, lane.batch, lane.trace);
    $("lanes").append(slot);
  }
}

function stopRace() {
  clearTimeout(watchdog);
  pending?.worker?.terminate();
  pending = null;
  raceRunning = false;
  for (const lane of lanes) {
    lane.worker?.terminate();
    lane.worker = null;
  }
  $("start").textContent = "Race again";
}

function cancelRace(reason = "Race stopped. Start again when you’re ready.") {
  if (pending) useSample();
  else { stopRace(); resetScores(); }
  $("verdict").textContent = reason;
}

function drawScores(elapsed) {
  const high = Math.max(...lanes.map(l => l.count));
  const top = Math.max(1, Math.ceil(high * duration / Math.max(1, elapsed)));
  $("scale").textContent = "0 – " + top.toLocaleString() + " copies · 5 seconds";
  for (const lane of lanes) {
    $(lane.id + "Path").setAttribute("points", lane.points
      .map(([time, count]) => (900 * time / duration) + "," + (128 - 124 * count / top)).join(" "));
  }
  $("clock").textContent = ((duration - elapsed) / 1000).toFixed(1) + "s";
  $("raceTime").style.width = (elapsed / duration * 100) + "%";
}

function showOutput(lane, output, previous) {
  const chips = output.map(t => {
    const chip = element("span", t.kind, t.text);
    chip.title = types[t.kind] || t.kind;
    return chip;
  });
  if (customFile || lane.done || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    lane.batch.textContent = raceInput.marks ? "Token preview" : "First bytes · hex by class";
    lane.trace.replaceChildren(...chips);
    return;
  }
  // Show a slowed-down sample. Distance follows completed work, never
  // an assumed winner or a timer-based estimate of the number of tokens.
  lane.batch.textContent = "Sampled tokens · 1 loop per 25M copies";
  const tape = element("div", "tape", "");
  const sequence = element("div", "sequence", "");
  sequence.append(...chips);
  tape.append(sequence, sequence.cloneNode(true), sequence.cloneNode(true));
  lane.trace.replaceChildren(tape);
  const distance = 25000000;
  const shift = (previous % distance) / distance;
  const end = shift + ((lane.count - previous) % distance) / distance;
  tape.animate([shift, end].map(x => ({ transform: "translateX(" + (-100 * x / 3) + "%)" })),
               { duration: 75, fill: "forwards" });
}

function progress(lane, data) {
  if (!data.count && data.done) return cancelRace("No complete batches. Please retry.");
  const elapsed = data.stamp - raceStart;
  const preview = raceInput.bytes.subarray(0, data.marks.length);
  const output = raceInput.marks ?
    readTokens(data.marks, new TextDecoder().decode(preview)).slice(0, 12) :
    Array.from(data.marks.subarray(0, 12), (mark, i) => ({
      kind: names[mark].toLowerCase(), text: hexByte(preview[i])
    }));
  const previous = lane.count;
  lane.count = data.count;
  lane.done = data.done;
  lane.points.push([elapsed, lane.count]);
  lane.copies.textContent = lane.count.toLocaleString();
  const size = raceInput.bytes.length;
  const total = raceInput.marks ? (lane.count * raceInput.total).toLocaleString() + " tokens" :
    (lane.count * size).toLocaleString() + " bytes";
  const rate = (lane.count * size / (elapsed * 1000)).toLocaleString(undefined, { maximumFractionDigits: 1 });
  lane.total.textContent = customFile ? total + " · " + rate + " MB/s" : total;
  showOutput(lane, output, previous);
  drawScores(Math.max(...lanes.map(l => l.points.at(-1)[0])));
  if (!lanes.every(l => l.done)) return;
  stopRace();
  const [fast, slow] = [...lanes].sort((a, b) => b.count - a.count);
  const ratio = fast.count / slow.count;
  const result = ratio < 1.005 ? "Within 0.5% of each other" :
    fast.title + " processed " + ratio.toFixed(2) + "× as many copies";
  $("verdict").textContent = result + " · Outputs matched";
}

function startRace() {
  if (raceRunning) return cancelRace();
  resetScores();
  if (textMode) return startTextRace();
  raceRunning = true;
  error("");
  $("verdict").textContent = "Warming up both readers…";
  $("start").textContent = "Stop";
  watchdog = setTimeout(() => cancelRace("Race timed out. Please retry."), 12000);
  let waiting = lanes.length;
  for (const lane of lanes) {
    const worker = lane.worker = spawnWorker();
    worker.onerror = () => {
      if (lane.worker === worker) cancelRace("Worker failed. No result.");
    };
    worker.onmessage = ({ data }) => {
      if (lane.worker !== worker) return;
      if (data.error) return cancelRace(data.error + ". No result.");
      if (data.action === "ready" && --waiting === 0) {
        raceStart = performance.timeOrigin + performance.now() + 120;
        for (const other of lanes) {
          other.worker.postMessage({ action: "go", start: raceStart, deadline: raceStart + duration });
        }
        $("verdict").textContent = raceInput.marks ? "Tokenizing page 1…" : "Classifying the whole file…";
      } else if (data.action === "progress") {
        try { progress(lane, data); }
        catch (err) { cancelRace(err.message); }
      }
    };
    worker.postMessage({ action: "prepare", wasm: lane.id === "blood" ? decode(wasm) : null,
      bytes: raceInput.bytes, marks: raceInput.marks, copies: raceInput.copies });
  }
}

function toggleRace() {
  try { startRace(); }
  catch (err) { cancelRace(err.message); }
}
$("start").onclick = toggleRace;
