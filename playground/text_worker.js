// Appended to either the Blood worker or the offline PDF.js bundle.
// Use one disposable worker per lane. Neither lane loads external resources.
(() => {
  let raw, blood;
  async function readText() {
    const start = performance.now();
    const pages = [];
    let total, bytes = 0;
    const encoder = new TextEncoder();
    const pdf = blood ? null : await self.pdfjsLib.getDocument({
      data: raw, stopAtErrors: true, disableFontFace: true, useSystemFonts: false,
      useWorkerFetch: false, useWasm: false, disableWorkerRendering: true, verbosity: 0,
    }).promise;
    if (pdf && (!pdf.numPages || pdf.numPages > 4096)) throw Error("Invalid or excessive page count.");
    for (let index = 0; ; index++) {
      let value = "", issue = "";
      if (blood) {
        const result = inspectPageBytes({ raw, flateEol: "strict" }, index, true);
        if (!result.count || (index && total !== result.count)) throw Error(result.note || "Invalid page count.");
        total = result.count;
        value = result.value || "";
        issue = result.note || (result.missed ? `${result.missed} unmapped code${result.missed === 1 ? "" : "s"}` : "");
      } else {
        total = pdf.numPages;
        let page;
        try {
          page = await pdf.getPage(index + 1);
          const reader = page.streamTextContent().getReader();
          while (true) {
            const chunk = await reader.read();
            if (chunk.done) break;
            for (const item of chunk.value.items) {
              if (typeof item.str === "string") value += item.str;
              if (value.length > 1024 * 1024) {
                await reader.cancel(new Error("Text limit"));
                throw Error("Text limit");
              }
            }
          }
        } catch {
          value = "";
          issue = "PDF.js could not read this page or exceeded its text limit.";
        } finally { page?.cleanup(); }
      }
      bytes += encoder.encode(value).length;
      if (bytes > 32 * 1024 * 1024) throw Error("Text exceeds 32 MiB.");
      pages.push({ value, issue });
      if (pages.length === total) break;
      self.postMessage({ action: "progress", count: pages.length, total });
    }
    self.postMessage({ action: "done", pages, elapsed: performance.now() - start });
  }

  self.onmessage = async ({ data }) => {
    try {
      if (data.action === "prepare") {
        raw = data.raw;
        blood = !!data.wasm;
        if (blood) load(data.wasm);
        self.postMessage({ action: "ready" });
      } else if (data.action === "go") {
        await readText();
      }
    } catch (error) {
      const reason = blood ? error?.message || "Visceral could not read this PDF." : "PDF.js could not open or extract this PDF.";
      self.postMessage({ error: reason });
    }
  };
})();
