// The headings explain this particular fixture. Token boundaries and classes
// always come from Visceral. No answer list is used to split the stream.
let stream, sourceText;
const types = { w: "Word", n: "Name", i: "Integer", s: "String" };
const steps = [
  ["The sample", "How a PDF says hello",
    "You see a greeting. Inside the PDF, five instructions tell a viewer how to put it on the page. Press Play to follow the parser."],
  ["Inside the file", "Find the instructions",
    "A PDF stores page instructions in a block called a content stream. Using the length from each dictionary, Visceral decodes the same 44 bytes from both sample files."],
  ["Reading bytes", "Where does a word end?",
    "Each letter here takes one byte. Visceral reads B, then T, then a line break. That break separates BT from what comes next.", 0],
  ["Making tokens", "Two letters, one token",
    "Visceral groups the B and T into one unit called a token. In PDF, BT means “begin text”. The next instructions describe that text.", 0],
  ["Reading a name", "Choose a font",
    "Tf selects Helvetica at size 18. The slash starts the font name. In a second example, #31 encodes the digit 1. Both spellings give Visceral the same two bytes.", 1],
  ["Reading numbers", "Move to the starting point",
    "Td moves the text position. Starting at the bottom left, go 72 points right and 720 points up. That puts the greeting near the top of the page.", 2],
  ["Reading a string", "Keep the space",
    "The parentheses mark the edges of the string. Visceral removes them and keeps the space after the comma. Here we can read the decoded bytes as ASCII.", 3],
  ["Reading the command", "Show the greeting",
    "The string gives the viewer the text. Tj is the command to show it, using the font, size and position we just saw.", 3],
  ["Closing the text", "Finish the text block",
    "ET means “end text”. It closes the block that BT started. That’s the last instruction in this sample.", 4],
  ["The result", "Ten tokens, five commands",
    "Visceral grouped the tokens into five commands and checked their operands. A viewer draws the page. Try timing this same tokenization in two languages."],
];
let tokens, tokenMarks, byteClasses, instructions, fontNames, greeting;
let step = 0, timer;

function element(tag, cls, value) {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = value;
  return node;
}

function readTokens(marks, text = sourceText) {
  const items = [];
  if (marks.length !== text.length) throw new Error("Incomplete token marks.");
  for (let i = 0; i < marks.length; i++) {
    const kind = String.fromCharCode(marks[i]);
    if (kind === " ") continue;
    if (types[kind]) items.push({ kind, start: i, text: "" });
    else if (kind !== "+" || !items.length || marks[i - 1] === 32) throw new Error("Invalid token mark.");
    items[items.length - 1].text += text[i];
  }
  return items;
}

// Blood emits token starts in operand order and ends each instruction
// with 255. Check every offset against the original token marks.
function readInstructions(offsets, items = tokens) {
  const groups = [];
  let group = [], index = 0;
  for (const start of offsets) {
    if (start === 255) {
      if (!group.length || items[group.at(-1)].kind !== "w") throw new Error("Missing operator.");
      groups.push(group);
      group = [];
    } else {
      if (items[index]?.start !== start || (group.length && items[index - 1].kind === "w"))
        throw new Error("Unexpected instruction offset.");
      group.push(index++);
    }
  }
  if (group.length || index !== items.length) throw new Error("Incomplete instructions.");
  return groups;
}

function setupMatrices({ marks, offsets }) {
  const text = new TextDecoder().decode(decode(samples.matrices));
  const items = readTokens(marks, text);
  const groups = readInstructions(offsets, items);
  const meanings = {
    q: "Save the graphics state.", Q: "Restore the saved graphics state.",
    cm: "Combine six numbers with the current transformation matrix.",
    re: "Start a rectangular path at (0, 0) with width 40 and height 20.",
    W: "Request clipping with the nonzero winding rule. The rectangle is still pending.",
    n: "End the path without painting. The rectangle now limits what a viewer can draw until Q.",
    BT: "Begin a text object.", ET: "End the text object.",
    Tm: "Set the text and text line matrices from six numbers.",
    TL: "Set the distance between text lines.",
    rg: "Set the fill colour using red, green and blue.",
    K: "Set the stroke colour using cyan, magenta, yellow and black.",
  };
  const controls = $("matrixOps");
  for (const group of groups) {
    const first = items[group[0]], word = items[group.at(-1)];
    const button = element("button", "quiet", word.text);
    button.setAttribute("aria-pressed", "false");
    button.onclick = () => {
      const end = word.start + word.text.length;
      for (const other of controls.children) other.setAttribute("aria-pressed", String(other === button));
      $("matrixSource").replaceChildren(text.slice(0, first.start),
        element("mark", "", text.slice(first.start, end)), text.slice(end));
      const range = first.start === end - 1 ? "Byte " + first.start : "Bytes " + first.start + "–" + (end - 1);
      $("matrixReading").textContent = range + " · " + meanings[word.text];
    };
    controls.append(button);
  }
  controls.children[1].click();
}

function setupLesson({ marks, classes, offsets, plain, flate, fonts, greeting: decoded }) {
  stream = flate.decoded;
  sourceText = new TextDecoder().decode(stream);
  tokenMarks = marks;
  tokens = readTokens(marks);
  byteClasses = classes;
  fontNames = fonts;
  // Fail visibly if a different input or result needs different narration.
  if (tokens.map(t => t.text).join(" ") !== "BT /F1 18 Tf 72 720 Td (Hello, Blood!) Tj ET" ||
      tokens.map(t => t.kind).join("") !== "wniwiiwsww" || classes.length !== stream.length) {
    throw new Error("Unexpected tokens. Review the lesson for this sample.");
  }
  if (!decoded || decoded.end !== tokens[7].start + tokens[7].text.length ||
      decoded.written !== decoded.preview.length ||
      String.fromCharCode(...decoded.preview) !== tokens[7].text.slice(1, -1)) {
    throw new Error("Unexpected literal value in the greeting.");
  }
  greeting = decoded;
  instructions = readInstructions(offsets);
  for (const [id, name, result] of [["file", "Unfiltered", plain], ["flate", "FlateDecode", flate]]) {
    const { start, end, next } = result;
    const button = element("button", "", name + " · bytes " + start + "–" + (end - 1) +
      " → " + result.decoded.length + " decoded · next " + next + " · object ends at " + result.objectEnd);
    button.onclick = () => { show("explore"); loadSample(id, start); };
    $("sources").append(button);
  }
  $("download").href = URL.createObjectURL(new Blob([decode(samples.file)], { type: "application/pdf" }));
  steps.forEach(([,title], i) => {
    const button = element("button", "", "");
    button.title = title;
    button.setAttribute("aria-label", "Step " + (i + 1) + ", " + title);
    button.onclick = () => jump(i);
    $("steps").append(button);
  });
  for (const id of ["play", "compare", "raceFile", "choose"]) $(id).disabled = false;
  drawLesson();
  useSample();
}

function showStream(active) {
  const lines = sourceText.split("\n");
  $("code").replaceChildren();
  let offset = 0;
  for (const [i, line] of lines.entries()) {
    const row = element("div", "codeLine", "");
    row.append(element("span", "lineNo", String(i + 1)));
    let pos = offset;
    tokens.forEach((t, j) => {
      if (t.start < offset || t.start >= offset + line.length) return;
      row.append(sourceText.slice(pos, t.start));
      const selected = active.includes(j);
      const word = element("span", "part " + t.kind, t.text);
      if (selected) {
        row.classList.add("current");
        word.classList.add("lit");
      }
      row.append(word);
      pos = t.start + t.text.length;
    });
    if (step === 2 && i === 0) row.append(element("span", "break", "↵"));
    $("code").append(row);
    offset += line.length + 1;
  }
  $("code").classList.toggle("pointing", !!active.length);
  $("paper").className = step === 5 ? "pin" : step === 6 ? "space" : [7, 9].includes(step) ? "reveal" : "";
}

function diagram(active) {
  const area = $("focus");
  area.replaceChildren();
  const chip = (value, hint, kind = "") => {
    const item = element("div", "piece " + kind, "");
    item.append(element("b", "", value), element("small", "", hint));
    area.append(item);
  };
  const arrow = () => area.append(element("span", "flowArrow", "→"));
  if (step === steps.length - 1) {
    const button = element("button", "quiet", "Try the live race →");
    button.onclick = () => { useSample(); show("race"); };
    area.append(button);
  } else if (!step) {
    chip(stream.length, "bytes");
    arrow();
    chip(tokens.length, "tokens");
    arrow();
    chip(instructions.length, "commands");
  } else if (step === 1) {
    chip("stream", "Start");
    arrow();
    chip(stream.length, "Bytes");
    arrow();
    chip("endstream", "End");
  } else if (step === 2) {
    for (let i = 0; i < 3; i++) {
      const label = names[byteClasses[i]];
      chip(describe(stream[i])[0], label, label.toLowerCase());
    }
  } else if (step === 3) {
    for (const char of tokens[0].text) chip(char, "Byte", "regular");
    arrow();
    chip(tokens[0].text, "One token", "w");
  } else if (step === 4) {
    const [font, escaped] = fontNames;
    const example = new TextDecoder().decode(decode(samples.escapedFont));
    chip(sourceText.slice(font.start, font.end), `Page [${font.start}, ${font.end})`, "n");
    chip(example.slice(escaped.start, escaped.end), `Example [${escaped.start}, ${escaped.end})`, "n");
    arrow();
    chip(Array.from(font.value, hexByte).join(" "), "Name (hex)", "n");
  } else if (step === 6) {
    chip(String.fromCharCode(...greeting.preview), greeting.written + " decoded bytes", "s");
  } else {
    const roles = {
      5: ["Right", "Up", "Move"],
      7: ["Text", "Show"],
      8: ["End text"],
    }[step];
    active.forEach((index, i) => chip(tokens[index].text, roles[i], tokens[index].kind));
  }
}

function drawLesson() {
  const [stage, title, body, command] = steps[step];
  const group = instructions[command] || [];
  const active = step === 6 ? group.slice(0, 1) : group;
  const last = tokens[active.at(-1)];
  $("byteCount").textContent = last
    ? "Bytes " + tokens[active[0]].start + "–" + (last.start + last.text.length - 1)
    : stream.length + " bytes";
  $("stepNumber").textContent = "Step " + (step + 1) + " of " + steps.length;
  $("stage").textContent = stage;
  $("headline").textContent = title;
  $("caption").textContent = body;
  $("previousStep").disabled = step === 0;
  $("nextStep").disabled = step === steps.length - 1;
  Array.from($("steps").children).forEach((button, i) => {
    button.className = i < step ? "past" : "";
    button.setAttribute("aria-current", i === step ? "step" : "false");
  });
  showStream(active);
  diagram(active);
  buttonState();
}

function buttonState() {
  $("playText").textContent = timer ? "Pause" : step === 0 ? "Play walkthrough"
    : step === steps.length - 1 ? "Replay" : "Play";
  $("playIcon").setAttribute("d", timer ? "M5 4h5v16H5zM14 4h5v16h-5z" : "M6 4v16l14-8z");
}

function pauseTour() {
  clearTimeout(timer);
  timer = undefined;
  buttonState();
}

function jump(index) {
  pauseTour();
  step = index;
  drawLesson();
}

function schedule() {
  clearTimeout(timer);
  timer = step === steps.length - 1 ? undefined : setTimeout(() => {
    step++;
    schedule();
  }, 6400 / Number($("speed").value));
  drawLesson();
}

$("play").onclick = () => {
  if (timer) return pauseTour();
  if (step === steps.length - 1) step = 0;
  if (step === 0) step++;
  schedule();
};
$("previousStep").onclick = () => jump(step - 1);
$("nextStep").onclick = () => jump(step + 1);
$("speed").onchange = () => { if (timer) schedule(); };
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    pauseTour();
    if (raceRunning) cancelRace("Race stopped when the tab became hidden. Run again to compare.");
  }
});

function showExtraction(rows) {
  const source = new TextDecoder("ascii").decode(decode(samples.fontStream));
  const buttons = $("fontPieces");
  let result = "";
  for (let i = 0; i < rows.length; i += 7) {
    const [start, end, font, size] = rows.slice(i, i + 4);
    const values = Array.from(rows.slice(i + 4, i + 4 + size));
    const text = String.fromCodePoint(...values);
    result += text;
    const button = element("button", "quiet", text === " " ? "Space" : text || "Position");
    button.onclick = () => {
      for (const b of buttons.children) b.setAttribute("aria-pressed", b === button);
      $("fontStream").replaceChildren(source.slice(0, start), element("mark", "", source.slice(start, end)),
                                      source.slice(end));
      const points = values.map(n => "U+" + n.toString(16).toUpperCase().padStart(4, "0"));
      const label = size ? (font === 1 ? "/East" : "/West") + " · " + points.join(" ")
                         : "Position adjustment · no text";
      const objects = size ? ` · Font ${font} 0 R → ToUnicode ${rows[i + 6]} 0 R` : "";
      $("fontDetail").textContent = label + objects + " · Bytes [" + start + ", " + end + ")";
    };
    buttons.append(button);
  }
  $("fontText").textContent = result;
  buttons.children[2].click();
}
