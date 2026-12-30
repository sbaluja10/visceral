// Full-document extraction is a single timed pass. The existing scan
// benchmarks still compare byte marks over a fixed five-second interval.
let textMode = false;
function changeRaceMode(text) {
  if (!ready || text === textMode) return;
  if (pending) {
    const file = pending.file;
    textMode = text;
    return compareFile(file);
  }
  stopRace();
  textMode = text;
  if (!customFile) {
    useSample();
    toggleRace();
  } else if (!text && customFile.unprepared) {
    compareFile(new File([customFile.raw], customFile.name));
  } else selectInput(!!customFile.page);
}
$("textMode").onclick = () => changeRaceMode(true);
$("scanMode").onclick = () => changeRaceMode(false);

function resetTextScores() {
  $("clock").textContent = "1 pass";
  $("raceTime").style.width = "0%";
  for (const lane of lanes) {
    const slot = element("div", "lane " + lane.id, "");
    const title = element("div", "laneName", "");
    const blood = lane.id === "blood";
    title.append(element("h2", "", blood ? "Visceral" : "PDF.js"),
      element("span", "", blood ? "Blood · Wasm" : "Mozilla · JavaScript"));
    lane.fraction = 0;
    lane.time = element("strong", "elapsed", "—");
    lane.total = element("div", "tokenTotal", "Waiting to start");
    lane.batch = element("div", "batch", "");
    lane.preview = element("div", "raceText", "");
    lane.preview.dir = "auto";
    lane.preview.tabIndex = 0;
    slot.append(title, lane.time, lane.total, lane.batch, lane.preview);
    $("lanes").append(slot);
  }
}

function showTextPage() {
  const index = $("resultPage").selectedIndex;
  for (const lane of lanes) {
    const page = lane.result.pages?.[index];
    lane.batch.textContent = lane.result.error ? "" : page?.issue || (page ? "Extracted text" : "Page unavailable");
    lane.preview.textContent = page?.value || (page && !page.issue ? "No text" : "");
  }
}
$("resultPage").onchange = showTextPage;

function compareTextResults() {
  stopRace();
  const [a, b] = lanes.map(l => l.result);
  const total = Math.max(a.pages?.length || 0, b.pages?.length || 0);
  let matched = 0, firstIssue = -1, hasText = false;
  for (let i = 0; i < total; i++) {
    const left = a.pages?.[i], right = b.pages?.[i];
    const status = !left || !right || left.issue || right.issue ? "Incomplete" :
      left.value === right.value ? "Match" : "Different";
    if (status === "Match") matched++;
    else if (firstIssue < 0) firstIssue = i;
    if (left?.value?.trim()) hasText = true;
    $("resultPage").add(new Option(`${i + 1} · ${status}`));
  }
  $("textResults").hidden = !total;
  $("matchStatus").textContent = `${matched} of ${total} ${total === 1 ? "page" : "pages"} matched exactly`;
  $("resultPage").selectedIndex = Math.max(0, firstIssue);
  showTextPage();
  let verdict = "Text differs or extraction is incomplete · No winner";
  if (!total) verdict = "Neither reader could extract this file.";
  else if (matched === total) {
    const faster = a.elapsed < b.elapsed ? "Visceral" : "PDF.js";
    const difference = Math.abs(a.elapsed - b.elapsed);
    verdict = !hasText ? "No text on any page · No winner" :
      (difference < 0.1 ? "Within 0.1 ms" : `${faster} finished ${difference.toFixed(1)} ms sooner`) + " · Text matched";
  }
  if (total && [a, b].some(r => r.pages?.some(p => !p.issue && !p.value.trim()))) {
    verdict = "Pages without text · Extraction may be incomplete. Scans need OCR. · No winner";
  }
  $("verdict").textContent = verdict;
}

function textWorker(blood) {
  const source = blood ? $("engine").textContent : decode($("pdfjs").textContent);
  const url = URL.createObjectURL(new Blob([source, "\n", $("textWorker").textContent], { type: "text/javascript" }));
  try { return new Worker(url); }
  finally { URL.revokeObjectURL(url); }
}

function startTextRace() {
  raceRunning = true;
  error("");
  $("start").textContent = "Stop";
  $("verdict").textContent = "Preparing Visceral and PDF.js…";
  const raw = customFile?.raw || decode(samples.file);
  let waiting = lanes.length;
  watchdog = setTimeout(() => cancelRace("Text race timed out. No result."), 120000);
  for (const lane of lanes) {
    const blood = lane.id === "blood";
    const worker = lane.worker = textWorker(blood);
    worker.onerror = worker.onmessageerror = () => {
      if (lane.worker === worker) cancelRace("Text worker failed. No result.");
    };
    worker.onmessage = ({ data }) => {
      if (lane.worker !== worker) return;
      if (data.action === "ready") {
        if (--waiting === 0) {
          $("verdict").textContent = "Extracting text from every page…";
          for (const other of lanes) {
            other.total.textContent = "Opening PDF…";
            other.worker.postMessage({ action: "go" });
          }
        }
        return;
      }
      if (data.action === "progress") {
        lane.total.textContent = `${data.count} of ${data.total} pages`;
        lane.fraction = data.count / data.total;
      } else {
        if (waiting) return cancelRace("Couldn’t prepare both readers.");
        worker.terminate();
        lane.worker = null;
        lane.result = data;
        lane.fraction = 1;
        if (data.error) lane.total.textContent = data.error;
        else {
          const errors = data.pages.filter(p => p.issue).length;
          lane.time.textContent = data.elapsed.toFixed(1) + " ms";
          const count = data.pages.length;
          lane.total.textContent = `${count} ${count === 1 ? "page" : "pages"} processed · ${errors} with issues`;
        }
      }
      $("raceTime").style.width = (lanes[0].fraction + lanes[1].fraction) * 50 + "%";
      if (lanes.every(l => l.result)) compareTextResults();
    };
    worker.postMessage({ action: "prepare", raw, wasm: blood ? decode(wasm) : null });
  }
}
