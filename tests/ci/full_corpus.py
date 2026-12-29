"""Measure text coverage on main. Keep digests, never PDF bytes or text."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import resource
import subprocess
from tempfile import TemporaryDirectory

from tests.text_corpus import diagnostics, runner
from tests.text_corpus.controls import controls
from . import full_characters, full_inputs, full_truth

DOCUMENTS, PAGES = 11597, 116272
VERSIONS = {"PyMuPDF": "1.26.7", "pypdfium2": "5.16.1"}
INVOICES = 1000
REPORT = runner.ROOT / ".reports/full-corpus"


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))


def measure(task):
    from rapidfuzz.distance import Levenshtein

    directory, key, group = task
    data = (directory / key).read_bytes()
    if sha256(data).hexdigest() != key:
        raise ValueError(f"Changed PDF {key}")
    pages = []
    result = runner.worker(directory / "worker", data, timeout=120, limits=limits, page_text=pages)
    texts = runner.reference_pages(data, record_unicode_errors=True)
    refs = {name: runner.describe(text) for name, text in texts.items()}
    characters = full_characters.count(pages, texts, Levenshtein.distance) if pages else full_characters.empty()
    return dict(sha256=key, corpus=group, head=result, characters=characters, **refs)


def score(row, failures=None):
    """Count every physical page, including all pages of unopened files."""
    head = row["head"]
    n = row["mupdf"]["pages"]
    if n <= 0 or row["pdfium"]["pages"] != n:
        raise ValueError(f"Reference count mismatch on {row['sha256']}")
    if head["status"] in runner.FATAL or (head["status"] != "open" and head["pages"] != n):
        raise ValueError(f"Invalid worker result on {row['sha256']}: {head['status']}")
    pages = []
    for i in range(n):
        page = {"head": {"status": "open"} if head["status"] == "open" else head["page_results"][i]}
        for name in runner.REFERENCES:
            page[name] = row[name]["page_results"][i]
        pages.append(page)
    if failures is not None:
        diagnostics.record(failures, head, [head] * n if head["status"] == "open" else head["page_results"])
    documents = runner.counts([row], "head")
    # Blank references cannot earn a whole-PDF match, even when their digests agree.
    documents["readers_agree"] = int(
        head["status"] == row["mupdf"]["status"] == row["pdfium"]["status"] == "nonempty"
        and row["mupdf"]["lines"] == row["pdfium"]["lines"])
    return documents, runner.counts(pages, "head")


def verify_invoices(worker):
    """The separate generated corpus uses the same sequence as the archived run."""
    import pymupdf
    counts = full_truth.empty()
    for i in range(INVOICES):
        pages = (1, 4, 12, 24)[i % 4]
        lines = (1, 8, 24, 36)[(i // 4) % 4]
        font = ("helv", "cour", "tiro")[(i // 16) % 3]
        compress = (i // 48) % 2
        expected = []
        with pymupdf.open() as doc:
            for page in range(pages):
                rows = [f"Invoice {i:04d} Page {page+1:02d} Item {j+1:02d} Café £{(j*71+i+page)%120:03d}.50"
                        for j in range(lines)]
                doc.new_page(width=612, height=792).insert_text((40, 45), "\n".join(rows), fontsize=11, fontname=font)
                expected.append("".join(rows))
            data = doc.tobytes(deflate=compress, no_new_id=True, use_objstms=0, expand=int(not compress))
        answer = runner.worker(worker, data)
        if answer.get("pages") != pages or answer.get("lines") != runner.text_result(expected)["lines"]:
            raise ValueError(f"Invoice {i} failed")
        # The page-preserving digest above requires an exact match before credit.
        size = sum(map(len, expected))
        counts.update(cases=1, exact=1, reference=size, output=size)
    return counts


def main():
    versions = {p: version(p) for p in VERSIONS}
    if versions != VERSIONS or version("RapidFuzz") != full_characters.VERSION:
        raise ValueError("Unexpected reference or edit distance versions")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    REPORT.mkdir(parents=True, exist_ok=True)
    docs, pages, stops = Counter(), Counter(), Counter()
    failures = diagnostics.empty()
    characters = full_characters.empty()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        worker = runner.build(runner.ROOT, root, tagged=True, input_limit=full_inputs.MAX_PDF,
                              **runner.TAGGED_OPTIONS)
        if any(c["failed"] for c in controls(worker, worker, tagged=True)):
            raise ValueError("Text extraction controls failed")
        invoices = verify_invoices(worker)
        known_text = dict(invoices=invoices, **full_truth.measure(worker, limits))
        files = full_inputs.prepare(root)
        tasks = [(root, key, files[key]) for key in sorted(files, key=lambda h: -(root / h).stat().st_size)]
        with gzip.open(REPORT / "digests.jsonl.gz", "wt", compresslevel=1) as output, \
                ProcessPoolExecutor(max_workers=3) as pool:
            for row in pool.map(measure, tasks):
                documents, physical = score(row, failures)
                docs.update(documents)
                pages.update(physical)
                for name, counts in characters.items():
                    counts.update(row["characters"][name])
                if row["head"]["status"] not in runner.COMPLETE:
                    stops[row["head"]["status"]] += 1
                print(json.dumps(row, separators=(",", ":")), file=output)
                if docs["total"] % 500 == 0:
                    print(f"{docs['total']} PDFs measured", flush=True)
    if (docs["total"], pages["total"]) != (DOCUMENTS, PAGES):
        raise ValueError("Incomplete corpus")
    summary = dict(revision=revision, documents=docs, pages=pages, first_errors=stops, failures=failures,
                   characters=characters, rapidfuzz=full_characters.VERSION, known_text=known_text,
                   membership=full_inputs.MEMBERSHIP, references=versions, invoice_controls=INVOICES)
    summary["allow_hybrid"] = runner.TAGGED_OPTIONS["hybrid"]
    summary["allow_linearized"] = runner.TAGGED_OPTIONS["linearized"]
    summary["allow_linearized_row_start"] = runner.TAGGED_OPTIONS["row_start"]
    summary["wide_simple_codespace"] = runner.TAGGED_OPTIONS["wide"]
    summary["empty_cmap_blocks"] = runner.TAGGED_OPTIONS["empty_blocks"]
    summary["empty_cmap_pair"] = runner.TAGGED_OPTIONS["empty_pair"]
    summary["bmp_identity_holes"] = runner.TAGGED_OPTIONS["identity_holes"]
    summary["legacy_cid_info"] = runner.TAGGED_OPTIONS["legacy_info"]
    summary["font_path_cmap_name"] = runner.TAGGED_OPTIONS["font_path"]
    summary["large_cmap_dict"] = runner.TAGGED_OPTIONS["large_dict"]
    summary["legacy_cmap_wrapper"] = runner.TAGGED_OPTIONS["legacy_wrapper"]
    summary["supplementary_carry"] = runner.TAGGED_OPTIONS["supplementary_carry"]
    summary["allow_flate_lf_before_eol"] = runner.TAGGED_OPTIONS["flate_lf_before_eol"]
    summary["counted_flate_eol"] = runner.TAGGED_OPTIONS["counted_flate"]
    summary["allow_standard_symbolic"] = runner.TAGGED_OPTIONS["standard_symbolic"]
    summary["allow_standard_type1"] = runner.TAGGED_OPTIONS["standard_type1"]
    summary["allow_tounicode_gaps"] = runner.TAGGED_OPTIONS["tounicode_gaps"]
    summary["allow_glyph_sequences"] = runner.TAGGED_OPTIONS["glyph_sequences"]
    summary["allow_adobe_cid"] = runner.TAGGED_OPTIONS["adobe_cid"]
    summary["allow_path_recovery"] = runner.TAGGED_OPTIONS["path_recovery"]
    summary["allow_confirmed_winansi"] = runner.TAGGED_OPTIONS["confirmed_winansi"]
    summary["allow_ec_typewriter"] = runner.TAGGED_OPTIONS["ec_typewriter"]
    summary["allow_short_mapsto"] = runner.TAGGED_OPTIONS["short_mapsto"]
    summary["allow_ts1"] = runner.TAGGED_OPTIONS["ts1"]
    summary["allow_pstricks_bullet"] = runner.TAGGED_OPTIONS["pstricks_bullet"]
    summary["allow_missing_descriptor_type"] = runner.TAGGED_OPTIONS["missing_type"]
    (REPORT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
