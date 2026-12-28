"""Original, redistributable PDF 1.7 files. No parser, writer library or benchmark inputs."""

from random import Random


class Document:
    def __init__(self, case):
        self.random = Random(case)
        self.eol = self.random.choice(["\n", "\r\n"])
        self.bodies = {}
        self.generations = {}
        self.reused = case % 3 == 0

    def add(self, body=""):
        number = len(self.bodies) + 1
        # A saved standalone table can retain generations from earlier reuse.
        generation = self.random.randrange(6) if self.reused else 0
        ref = f"{number} {generation} R"
        self.generations[ref] = generation
        self.bodies[ref] = body
        return ref

    def render(self, catalog, update):
        data = bytearray(b"%PDF-1.7")
        offsets = {}

        def put(text):
            data.extend(text.replace("\n", self.eol).encode("ascii"))

        def write(ref, body):
            offsets[ref] = len(data)
            put(f"{ref[:-1]}obj\n{body}\nendobj\n")

        def section(refs, previous=None):
            start = len(data)
            put("xref\n")
            # Table entries include exactly 20 bytes, even with a one-byte EOL.
            end = " \n" if self.eol == "\n" else "\n"
            if previous is None:
                put(f"0 {len(refs) + 1}\n0000000000 65535 f{end}")
            else:
                put(f"{refs[0].split()[0]} 1\n")
            for ref in refs:
                put(f"{offsets[ref]:010} {self.generations[ref]:05} n{end}")
            prev = "" if previous is None else f" /Prev {previous}"
            put(f"trailer\n<< /Size {len(self.bodies) + 1} /Root {catalog}{prev} >>\n")
            put(f"startxref\n{start}\n%%EOF\n")
            return start

        put("\n% synthetic page tree\n")
        order = list(self.bodies)
        self.random.shuffle(order)
        for ref in order:
            write(ref, self.bodies[ref])
        previous = section(list(self.bodies))
        if update:
            ref, body = update
            write(ref, body)
            section([ref], previous)
        return bytes(data)


def generate(case):
    pdf = Document(case)
    rng = pdf.random
    catalog = pdf.add()
    resources = pdf.add("<< >>")
    streams = []
    for i in range(rng.randint(1, 4)):
        # Adjacent decoded streams must still separate the Q and q tokens.
        drawing = f"q {rng.randrange(200)} {10 + i} 25 30 re S Q "
        encoding = ""
        if rng.randrange(2):
            drawing = drawing.encode("ascii").hex() + ">"
            encoding = " /Filter /ASCIIHexDecode"
        length = str(len(drawing))
        if rng.randrange(2):
            length = pdf.add(length)
        streams.append(pdf.add(f"<< /Length {length}{encoding} >>\nstream\n{drawing}\nendstream"))

    def attributes(root=False):
        attrs = []
        if root or rng.randrange(4) == 0:
            attrs.append("/Resources " + rng.choice([resources, "<< >>"]))
        if root or rng.randrange(4) == 0:
            box = f"[-1.5 0 {rng.randrange(400, 800)} {rng.randrange(600, 1000)}]"
            attrs.append("/MediaBox " + (box if rng.randrange(2) else pdf.add(box)))
        if rng.randrange(4) == 0:
            attrs.append(f"/CropBox [4 8 {rng.randrange(260, 390)} 550]")
        if rng.randrange(2):
            rotation = str(rng.randrange(-2, 5) * 90)
            attrs.append("/Rotate " + (rotation if rng.randrange(2) else pdf.add(rotation)))
        return " ".join(attrs)

    def contents():
        mode = rng.randrange(4)
        if mode == 0:
            return ""
        if mode == 1:
            value = rng.choice(streams)
        else:
            value = "[" + " ".join(rng.choices(streams, k=rng.randrange(1, 5))) + "]"
            if mode == 3:
                value = pdf.add(value)
        return "/Contents " + value

    # Allocate leaves before building their parents. Neither object number nor
    # physical position determines the order of the flattened pages.
    leaves = [pdf.add() for _ in range(1 + case % 23)]
    rng.shuffle(leaves)
    update = None

    def branch(children, parent, depth):
        nonlocal update
        node = pdf.add()
        kids = []
        if depth and len(children) > 1:
            width = rng.randint(1, (len(children) + 1) // 2)
            for i in range(0, len(children), width):
                kids.append(branch(children[i:i + width], node, depth - 1))
        else:
            for leaf in children:
                kind = rng.choice(["Page", "P#61ge"])
                pdf.bodies[leaf] = f"<< /Type /{kind} /Parent {node} {attributes()} {contents()} >>"
                kids.append(leaf)
        link = f"/Parent {parent}" if parent else ""
        prefix = f"<< /Type /Pages {link} /Count {len(children)} {attributes(not parent)} /Kids"
        pdf.bodies[node] = f"{prefix} [{' '.join(kids)}] >>"
        if not parent and len(kids) > 1 and case % 5 == 1:
            # Replace only the root. The old revision is a complete PDF too.
            update = node, f"{prefix} [{' '.join(reversed(kids))}] >>"
        return node

    root = branch(leaves, None, case % 4)
    pdf.bodies[catalog] = f"<< /Type /Catalog /Pages {root} >>"
    return pdf.render(catalog, update)
