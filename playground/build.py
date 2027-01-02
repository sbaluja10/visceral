"""Compile the checked-out parser into one self-contained, offline HTML file."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / "build" / "playground" / "index.html"


def encode(data):
    return base64.b64encode(data).decode("ascii")


def build_wasm():
    env = os.environ.copy()
    if "BLOOD_WASM_LD" not in env and not shutil.which("wasm-ld") and shutil.which("rustc"):
        # LLVM's linker also ships with many Rust toolchains.
        rust = subprocess.run(["rustc", "--print", "target-libdir"], capture_output=True, text=True)
        if rust.returncode == 0:
            linker = Path(rust.stdout.strip()).parent / "bin" / "gcc-ld" / "wasm-ld"
            if linker.is_file():
                env["BLOOD_WASM_LD"] = str(linker)
    # Keep the web-only export and linker settings out of the native package.
    with tempfile.TemporaryDirectory(prefix="visceral-web-") as directory:
        target = Path(directory)
        shutil.copytree(HERE / "bridge", target, dirs_exist_ok=True)
        shutil.copytree(ROOT / "src", target / "src")
        shutil.copyfile(ROOT / "tests/integration/page_index.blood", target / "src/page_index.blood")
        shutil.copyfile(ROOT / "tests/integration/xobject_pages.blood", target / "src/xobject_pages.blood")
        subprocess.run(
            ["blood", "build", "visceral", "--target", "wasm32-unknown-unknown",
             "--emit", "cdylib", "--release", "-o", "visceral.wasm"],
            cwd=target, env=env, check=True,
        )
        return (target / "visceral.wasm").read_bytes()


def pdf_library():
    """Embed the pinned browser helper and its license. No network at runtime."""
    cache = ROOT / "build" / "pdf-lib-1.17.1.tgz"
    if cache.is_file():
        archive = cache.read_bytes()
    else:
        archive = subprocess.check_output([
            "curl", "-fsSL", "--max-time", "60", "--retry", "2",
            "https://registry.npmjs.org/pdf-lib/-/pdf-lib-1.17.1.tgz",
        ])
    if hashlib.sha256(archive).hexdigest() != "a7cc1eaf12e41e612a7be581162a63b18118aefc01e90f6a1f35347b1f324a1c":
        raise ValueError(f"Unexpected pdf-lib archive. Check or remove {cache}")
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        cache.write_bytes(archive)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        license_text = package.extractfile("package/LICENSE.md").read().decode()
        script = package.extractfile("package/dist/pdf-lib.min.js").read().decode()
    return f"/* pdf-lib 1.17.1\n{license_text}*/\n" + script.split("//# sourceMappingURL=")[0]


def pdfjs_modules():
    # The two modules run together inside a single disposable classic worker.
    version = "6.5.438"
    cache = ROOT / "build" / f"pdfjs-dist-{version}.tgz"
    archive = cache.read_bytes() if cache.is_file() else subprocess.check_output([
        "curl", "-fsSL", "--max-time", "90", "--retry", "2",
        f"https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-{version}.tgz",
    ])
    if hashlib.sha256(archive).hexdigest() != "7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa":
        raise ValueError(f"Unexpected PDF.js archive. Check or remove {cache}")
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True, parents=True)
        cache.write_bytes(archive)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        license_text = package.extractfile("package/LICENSE").read().decode()
        if "*/" in license_text:
            raise ValueError("Unexpected PDF.js license delimiter")

        # file:// cannot reliably start a nested module worker. PDF.js already
        # supports a local message port when pdfjsWorker is present. Give its
        # parser a window binding to suppress automatic top-level port setup.
        def classic(name, parameter=""):
            source = package.extractfile(f"package/build/{name}.min.mjs").read().decode()
            body, marker, exports = source.rpartition("export{")
            if not marker or not exports.rstrip().endswith("};") or "export{" in body:
                raise ValueError("Unexpected PDF.js module layout")
            body = body.replace("import.meta.url", "self.location.href")
            note = f"// Visceral adapted PDF.js {version} {name} for a classic worker by scoping exports and replacing import.meta.url."
            return f'{note}\n(({parameter}) => {{ "use strict";\n{body}\n}})(self);\n'

        bundle = classic("pdf.worker", "window") + classic("pdf")
        return {"PDFJS": encode(bundle.encode()), "PDFJS_LICENSE": license_text}


def samples():
    cases = json.loads((ROOT / "tests/specification/content.json").read_text(encoding="utf-8"))
    inputs = {case["id"]: case["stream"].encode("latin-1") for case in cases}
    # The fixture's uncompressed object 5 has a known byte range. This is
    # fixture setup, not general PDF object resolution by the tokenizer.
    pdf = (ROOT / "fixtures/synthetic/hello.pdf").read_bytes()
    stream = pdf[379:423]
    if stream != inputs["hello"] or len(pdf) != 624:
        raise ValueError("Review hello.pdf, its page preview and the walkthrough together")
    return {
        "fontStream": encode(inputs["font-switch"]),
        "simpleRuns": encode(inputs["simple-runs"]),
        "emptyPathRuns": encode(inputs["empty-end-path"]),
        "emptyStrokeRuns": encode(inputs["empty-stroke"]),
        "winansi": encode(inputs["winansi-price"]),
        "identityRuns": encode(inputs["identity-h-runs"]),
        "hello": encode(stream),
        "escapedFont": encode(inputs["escaped-font-name"]),
        "tj": encode(inputs["mixed-text-array"]),
        "marked": encode(inputs["marked-actual-text"]),
        "shows": encode(inputs["pipeline-shows"]),
        "moves": encode(inputs["pipeline-moves"]),
        "extended": encode(inputs["pipeline-extended"]),
        "shading": encode(inputs["shading-paint"]),
        "extgstate": encode(inputs["named-graphics-state"]),
        "dashes": encode(inputs["line-dashes"]),
        "colourSpaces": encode(inputs["colour-spaces"]),
        "signed": encode(inputs["signed-and-decimal-numbers"]),
        "ascii85": encode(next(c["encoded"] for c in cases if c["id"] == "ascii85").encode("ascii")),
        "chain": encode(next(c["encoded"] for c in cases if c["id"] == "filter-chain").encode("ascii")),
        "png": encode(next(c["encoded"] for c in cases if c["id"] == "png-up").encode("ascii")),
        "tounicode": encode(inputs["tounicode"]),
        "bmp": encode(inputs["tounicode-bmp"]),
        "inline": encode(inputs["tounicode-inline"]),
        "bare": encode(inputs["tounicode-bare"]),
        "capacity": encode(inputs["tounicode-capacity"]),
        "shortTrailer": encode(inputs["tounicode-short-trailer"]),
        "legacyWrapper": encode(inputs["tounicode-legacy-wrapper"]),
        "fontPath": encode(inputs["tounicode-font-path"]),
        "emptyBlocks": encode(inputs["tounicode-empty-blocks"]),
        "matrices": encode(inputs["clipped-matrices"] + b" " + inputs["colour-pair"]),
        "adjacent": encode(inputs["delimiters-without-spaces"]),
        "literal": encode(inputs["unescaped-crlf"]),
        "hexString": encode(inputs["odd-hex-digit-padded-on-right"]),
        "space": encode(inputs["whitespace"] + b"\x0b"),
        "objects": encode(b"<</Parts[4 9 2 R<</Flag true>>]>>"),
        "all": encode(bytes(range(256))),
        "file": encode(pdf),
        "xrefGap": encode(b"%PDF-1.7\nxref\n0 1\n0000000000 65535 f \n\n"
                          b"trailer\n<< /Size 1 >>\nstartxref\n9\n%%EOF\n"),
        "flate": encode((ROOT / "fixtures/synthetic/hello-flate.pdf").read_bytes()),
        "packedFile": encode((ROOT / "fixtures/synthetic/hello-packed.pdf").read_bytes()),
        "xrefFile": encode((ROOT / "fixtures/synthetic/hello-xref.pdf").read_bytes()),
        "objectFile": encode((ROOT / "fixtures/synthetic/hello-objects.pdf").read_bytes()),
        "xobjects": encode((ROOT / "fixtures/synthetic/xobjects.pdf").read_bytes()),
        "pageTree": encode((ROOT / "tests/specification/page_tree.txt").read_bytes()),
    }


def main():
    wasm = build_wasm()
    page = (HERE / "index.html").read_text(encoding="utf-8")
    for name, value in {
        "STYLE": (HERE / "style.css").read_text(encoding="utf-8"),
        "PREVIEW": encode((HERE / "hello.png").read_bytes()),
        "ENGINE": "/*\n" + (ROOT / "docs/adobe-glyph-list.md").read_text(encoding="utf-8")
                  + (ROOT / "docs/adobe-cmaps.md").read_text(encoding="utf-8")
                  + (ROOT / "docs/fonttools.md").read_text(encoding="utf-8")
                  + "*/\n" + (HERE / "engine.js").read_text(encoding="utf-8"),
        "PDF": pdf_library() + "\n" + (HERE / "page.js").read_text(encoding="utf-8"),
        "APP": (HERE / "app.js").read_text(encoding="utf-8"),
        "WINANSI": (HERE / "winansi.js").read_text(encoding="utf-8"),
        "CMAP": (HERE / "tounicode.js").read_text(encoding="utf-8"),
        "XREF_STREAMS": (HERE / "xref_streams.js").read_text(encoding="utf-8"),
        "OBJECT_STREAMS": (HERE / "object_streams.js").read_text(encoding="utf-8"),
        "XOBJECTS": (HERE / "xobjects.js").read_text(encoding="utf-8"),
        "PAGE_TREE": (HERE / "page_tree.js").read_text(encoding="utf-8"),
        "RUNS": (HERE / "runs.js").read_text(encoding="utf-8"),
        "TOUR": (HERE / "tour.js").read_text(encoding="utf-8"),
        **pdfjs_modules(),
        "TEXT_WORKER": (HERE / "text_worker.js").read_text(encoding="utf-8"),
        "TEXT_RACE": (HERE / "text_race.js").read_text(encoding="utf-8"),
        "RACE": (HERE / "race.js").read_text(encoding="utf-8"),
        "WASM": encode(wasm),
        "SAMPLES": json.dumps(samples()),
    }.items():
        marker = f"<!--{name}-->"
        if page.count(marker) != 1:
            raise ValueError(f"Expected one {marker} in the playground template")
        page = page.replace(marker, value)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"{len(wasm):,} bytes of Blood WebAssembly in {OUTPUT}")


if __name__ == "__main__":
    main()
