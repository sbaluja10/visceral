const duration = 5000;
const lanes = [
  { id: "blood", title: "Visceral", language: "Blood · Wasm" },
  { id: "js", title: "JS reference", language: "JavaScript" },
];
let raceRunning = false, raceStart, watchdog;

function resetScores() {
  $("lanes").replaceChildren();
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
    lane.total = element("div", "tokenTotal", "0 tokens");
    lane.batch = element("div", "batch", "Input from hello.pdf");
    lane.trace = element("div", "trace", "");
    lane.trace.append(element("code", "", sourceText.replaceAll("\n", " ")));
    slot.append(title, lane.copies, lane.total, lane.batch, lane.trace);
    $("lanes").append(slot);
  }
}

function stopRace() {
  clearTimeout(watchdog);
  raceRunning = false;
  for (const lane of lanes) {
    lane.worker?.terminate();
    lane.worker = null;
  }
  $("start").textContent = "Race again";
}

function cancelRace(reason = "Race stopped. Start again when you’re ready.") {
  stopRace();
  resetScores();
  $("verdict").textContent = reason;
}

function drawScores(elapsed) {
  const high = Math.max(...lanes.map(l => l.count));
  const top = Math.max(1, Math.ceil(high * duration / elapsed / 1000000)) * 1000000;
  $("scale").textContent = "0 – " + (top / 1000000) + "M copies · 5 seconds";
  for (const lane of lanes) {
    $(lane.id + "Path").setAttribute("points", lane.points
      .map(([time, count]) => (900 * time / duration) + "," + (128 - 124 * count / top)).join(" "));
  }
  $("clock").textContent = ((duration - elapsed) / 1000).toFixed(1) + "s";
  $("raceTime").style.width = (elapsed / duration * 100) + "%";
}

function showOutput(lane, output, previous) {
  const chips = output.map(t => element("span", t.kind, t.text));
  if (lane.done || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    lane.batch.textContent = "Tokens from the latest copy";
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
  const output = readTokens(data.marks);
  const previous = lane.count;
  lane.count = data.count;
  lane.done = data.done;
  lane.points.push([elapsed, lane.count]);
  lane.copies.textContent = lane.count.toLocaleString();
  lane.total.textContent = (lane.count * output.length).toLocaleString() + " tokens";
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
  raceRunning = true;
  $("verdict").textContent = "Warming up both tokenizers…";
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
        $("verdict").textContent = "Tokenizing the same 44 bytes…";
      } else if (data.action === "progress") {
        try { progress(lane, data); }
        catch (err) { cancelRace(err.message); }
      }
    };
    worker.postMessage({ action: "prepare", wasm: lane.id === "blood" ? decode(wasm) : null,
      bytes: stream, marks: tokenMarks });
  }
}

$("start").onclick = () => {
  try { startRace(); }
  catch (err) { cancelRace(err.message); }
};
