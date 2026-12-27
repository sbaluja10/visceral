// The headings explain this particular fixture. Token boundaries and classes
// always come from Visceral. No answer list is used to split the stream.
const stream = decode(samples.hello);
const sourceText = new TextDecoder().decode(stream);
const types = { w: "Word", n: "Name", i: "Integer", s: "String" };
const steps = [
  ["The sample", "How a PDF says hello",
    "You see a greeting. Inside the PDF, five instructions tell a viewer how to put it on the page. Press Play to follow the parser."],
  ["Inside the file", "Find the instructions",
    "A PDF stores page instructions in a block called a content stream. We’ve picked out this page’s 44 bytes for Visceral to read."],
  ["Reading bytes", "Where does a word end?",
    "Each letter here takes one byte. Visceral reads B, then T, then a line break. That break separates BT from what comes next.", 0],
  ["Making tokens", "Two letters, one token",
    "Visceral groups the B and T into one unit called a token. In PDF, BT means “begin text”. The next instructions describe that text.", 0],
  ["Reading a name", "Choose a font",
    "The slash starts a name. /F1 points to Helvetica in this PDF. The number 18 sets the size. Tf comes last and tells the viewer to use both values.", 1],
  ["Reading numbers", "Move to the starting point",
    "Td moves the text position. Starting at the bottom left, go 72 points right and 720 points up. That puts the greeting near the top of the page.", 2],
  ["Reading a string", "Keep the space",
    "Parentheses wrap a string. The space after the comma belongs to the greeting. Visceral keeps the whole string together as one token.", 3],
  ["Reading the command", "Show the greeting",
    "The string gives the viewer the text. Tj is the command to show it, using the font, size and position we just saw.", 3],
  ["Closing the text", "Finish the text block",
    "ET means “end text”. It closes the block that BT started. That’s the last instruction in this sample.", 4],
  ["The result", "Ten tokens, five commands",
    "Visceral grouped the tokens into five commands and checked their operands. A viewer draws the page. Try timing this same tokenization in two languages."],
];
let tokens, tokenMarks, byteClasses, instructions;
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
function readInstructions(offsets) {
  const groups = [];
  let group = [], index = 0;
  for (const start of offsets) {
    if (start === 255) {
      if (!group.length || tokens[group.at(-1)].kind !== "w") throw new Error("Missing operator.");
      groups.push(group);
      group = [];
    } else {
      if (tokens[index]?.start !== start || (group.length && tokens[index - 1].kind === "w"))
        throw new Error("Unexpected instruction offset.");
      group.push(index++);
    }
  }
  if (group.length || index !== tokens.length) throw new Error("Incomplete instructions.");
  return groups;
}

function setupLesson(marks, classes, offsets) {
  tokenMarks = marks;
  tokens = readTokens(marks);
  byteClasses = classes;
  // Fail visibly if a different input or result needs different narration.
  if (tokens.map(t => t.text).join(" ") !== "BT /F1 18 Tf 72 720 Td (Hello, Blood!) Tj ET" ||
      tokens.map(t => t.kind).join("") !== "wniwiiwsww" || classes.length !== stream.length) {
    throw new Error("Unexpected tokens. Review the lesson for this sample.");
  }
  instructions = readInstructions(offsets);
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
  } else {
    const roles = {
      4: ["Font name", "Size", "Set font"],
      5: ["Right", "Up", "Move"],
      6: ["One string token"],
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
  for (let i = 0; i < rows.length; i += 6) {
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
      $("fontDetail").textContent = label + " · Bytes [" + start + ", " + end + ")";
    };
    buttons.append(button);
  }
  $("fontText").textContent = result;
  buttons.children[2].click();
}
