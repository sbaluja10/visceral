"""Compare the working tree with a trusted local revision on this machine."""

import argparse
import hashlib
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECLARATION = re.compile(r"^pub fn (bench_\w+)\(", re.MULTILINE)


def run(root, *args):
    return subprocess.check_output(args, cwd=root, env={**os.environ, "BLOOD_THREADS": "1"})


def revision(ref):
    return run(ROOT, "git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def environment():
    cpu = platform.processor()
    if platform.system() == "Linux":
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.partition(":")[2].strip()
                break
    elif platform.system() == "Darwin":
        cpu = run(ROOT, "sysctl", "-n", "machdep.cpu.brand_string").decode().strip()
    return dict(platform=platform.platform(), cpu=cpu, compiler=run(ROOT, "blood", "--version").decode().strip())


@contextmanager
def report(path):
    data = {}
    try:
        yield data
    except Exception as error:
        data["error"] = str(error)
        raise
    finally:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n")
        print(f"See {path.parent.name}/{path.name} for raw results.")


@contextmanager
def snapshot(rev):
    with tempfile.TemporaryDirectory(prefix="visceral-base-") as folder:
        root = Path(folder)
        with tarfile.open(fileobj=io.BytesIO(run(ROOT, "git", "archive", rev))) as archive:
            archive.extractall(root, filter="data")
        repin(root)
        yield root


def repin(root):
    """Build an older revision with the working tree's compiler. Reject any other manifest change."""
    pin = re.compile(r'toolchain: "[^"]*"')
    current = (ROOT / "package.blood").read_text()
    if pin.sub("", (root / "package.blood").read_text()) != pin.sub("", current):
        raise ValueError("Blood manifests differ. Review the dependencies before comparing.")
    for path in root.rglob("package.blood"):
        path.write_text(pin.sub(pin.search(current)[0], path.read_text()))
    # The locked verify revision follows the compiler release.
    shutil.copy(ROOT / "package.lock", root)


def workloads(root):
    """Compare the timed code and its synthetic fixtures, even at equal sizes."""
    result = {}
    for path in (root / "benchmarks/features").glob("*.blood"):
        source = path.read_bytes()
        digest = hashlib.sha256(source)
        for marker, fixture in (
            (b"visceral.saved_index_cases.", "fixtures/synthetic/saved_index.blood"),
            (b"visceral.saved_index_cases.", "fixtures/synthetic/hybrid.blood"),
            (b"visceral.saved_index_cases.", "fixtures/synthetic/linearized.blood"),
            (b"visceral.hybrid_cases.", "fixtures/synthetic/hybrid.blood"),
            (b"visceral.open_cases.", "fixtures/synthetic/repeated_leaf.blood"),
            (b"visceral.linear_cases.", "fixtures/synthetic/linearized.blood"),
            (b"visceral.reuse_cases.", "fixtures/synthetic/reuse.blood"),
            (b"visceral.xobject_example.", "tests/integration/xobject_pages.blood"),
            (b"xobjects.pdf", "fixtures/synthetic/xobjects.pdf"),
            (b"visceral.samples.", "fixtures/synthetic/streams.blood"),
            (b"visceral.picture_cases.", "fixtures/synthetic/picture.blood"),
            (b"visceral.picture_cases.", "fixtures/synthetic/type1_program.blood"),
            (b"visceral.picture_cases.", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.program_gap_cases.", "fixtures/synthetic/program_gaps.blood"),
            (b"visceral.program_gap_cases.", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.program_gap_cases.", "fixtures/synthetic/type1_program.blood"),
            (b"visceral.cff_reencoded.", "fixtures/synthetic/cff_reencoded.blood"),
            (b"visceral.cff_cases.", "fixtures/synthetic/cff.blood"),
            (b"visceral.cff_cases.", "fixtures/synthetic/reader.blood"),
            (b"visceral.type1_cases.symbols(", "fixtures/synthetic/pfa.blood"),
            (b"visceral.type1_cases.counted(", "fixtures/synthetic/pfa.blood"),
            (b"visceral.type1_cases.", "fixtures/synthetic/type1_program.blood"),
            (b"visceral.type1_cases.", "fixtures/synthetic/reader.blood"),
            (b"visceral.index_cases.", "tests/specification/index_compatibility_tests.blood"),
            (b"visceral.page_text_cases.encoding_metadata(", "fixtures/synthetic/encoding_metadata.blood"),
            (b"visceral.page_text_cases.encoding_metadata(", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.page_text_cases.cid(", "fixtures/synthetic/adobe_cid.blood"),
            (b"visceral.page_text_cases.bmp_identity(", "fixtures/synthetic/bmp_identity.blood"),
            (b"visceral.page_text_cases.font_names(", "fixtures/synthetic/font_names.blood"),
            (b"visceral.page_text_cases.tt_roman(", "fixtures/synthetic/macroman.blood"),
            (b"visceral.page_text_cases.macroman(", "fixtures/synthetic/macroman.blood"),
            (b"visceral.page_text_cases.differences(", "fixtures/synthetic/differences.blood"),
            (b"visceral.cork_cases.", "fixtures/synthetic/cork.blood"),
            (b"visceral.cork_cases.", "fixtures/synthetic/ts1.blood"),
            (b"visceral.type3_cases.", "fixtures/synthetic/type3_evidence.blood"),
            (b"visceral.type3_cases.", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.ts1_cases.", "fixtures/synthetic/ts1.blood"),
            (b"visceral.page_text_cases.pstricks(", "fixtures/synthetic/pstricks.blood"),
            (b"visceral.page_text_cases.reversed(", "fixtures/synthetic/reversed.blood"),
            (b"visceral.page_text_cases.many_fonts(", "fixtures/synthetic/font_resources.blood"),
            (b"visceral.page_text_cases.type3_marked(", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.page_text_cases.named_properties(", "fixtures/synthetic/named_properties.blood"),
            (b"visceral.page_text_cases.tagged(", "fixtures/synthetic/tagged_page_text.blood"),
            (b"visceral.invocations.", "fixtures/synthetic/invocations.blood"),
            (b"visceral.page_text_cases.", "fixtures/synthetic/page_text.blood"),
            (b"visceral.page_text_cases.", "fixtures/synthetic/reader.blood"),
            (b"visceral.research_glyphs.", "fixtures/synthetic/research_glyphs.blood"),
            (b"visceral.research_glyphs.", "fixtures/synthetic/type1_program.blood"),
            (b"visceral.research_glyphs.", "fixtures/synthetic/cff.blood"),
            (b"visceral.research_glyphs.", "fixtures/synthetic/type3_marked.blood"),
            (b"visceral.research_glyphs.", "fixtures/synthetic/reader.blood"),
            (b"visceral.empty_flate_form.", "fixtures/synthetic/empty_flate_form.blood"),
            (b"visceral.empty_flate_form.", "fixtures/synthetic/reader.blood"),
            (b"visceral.reader_cases.", "fixtures/synthetic/reader.blood"),
            (b"visceral.pages.Example", "examples/page_tree.blood"),
            (b"visceral.page_tests.", "tests/integration/page_index.blood"),
        ):
            if marker in source:
                digest.update((root / fixture).read_bytes())
        text = source.decode()
        names = DECLARATION.findall(text)
        if not names:
            continue
        namespaces = re.findall(r"^namespace[ \t]+([\w.]+)", text, re.MULTILINE)
        if len(namespaces) != 1:
            raise ValueError(f"Expected one benchmark namespace in {path.name}")
        for name in names:
            result[f"{namespaces[0]}.{name}"] = digest.hexdigest()
    return result


def batches(root):
    # Blood 0.0.25 generates a nested dispatcher that exceeds its resolver
    # depth at 190 cases. Bound the number of functions, keeping files intact.
    paths, count = [], 0
    for path in sorted((root / "benchmarks/features").glob("*.blood")):
        size = len(DECLARATION.findall(path.read_text()))
        if not size:
            continue
        if size > 128:
            raise ValueError(f"Split {path} into files with at most 128 benchmarks")
        if count + size > 128:
            yield paths
            paths, count = [], 0
        paths.append(str(path.relative_to(root)))
        count += size
    if not paths:
        raise ValueError("No native benchmarks found")
    yield paths


def measure(root):
    rows = []
    for paths in batches(root):
        try:
            raw = run(root, "blood", "--frozen", "--json", "bench", "--samples", "30", *paths)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"Native benchmark failed: {exc.output.decode(errors='replace')}") from exc
        payload = json.loads(raw)
        if not payload["ok"] or not payload["benchmarks"]:
            raise ValueError("Failed or empty native benchmark batch")
        rows.extend(payload["benchmarks"])
    if len({r["name"] for r in rows}) != len(rows):
        raise ValueError("Failed, missing or duplicate native benchmarks")
    sources = workloads(root)
    missing = sources.keys() - {row["name"] for row in rows}
    if missing:
        raise ValueError(f"Unmeasured native benchmarks: {sorted(missing)}")
    for row in rows:
        stats = row["stats"]
        if (len(row["batch_ns"]) != 30 or stats["samples"] != 30
                or not all(math.isfinite(t) and t > 0 for t in
                           [*row["batch_ns"], stats["median_ns_per_iter"], stats["p95_ns_per_iter"]])
                or not math.isfinite(stats["allocs_per_iter"]) or stats["allocs_per_iter"] < 0):
            raise ValueError(f"Invalid measurements for {row['name']}")
        row["workload_sha256"] = sources.get(row["name"])
    return rows


def compare(base, candidate):
    before = {r["name"]: r for r in base}
    after = {r["name"]: r for r in candidate}
    results = {}
    for name in sorted(before.keys() | after.keys()):
        if name not in before or name not in after:
            results[name] = dict(status="new" if name in after else "missing")
            continue
        a, b = before[name], after[name]
        if (not a["workload_sha256"] or a["workload_sha256"] != b["workload_sha256"]
                or a["bytes_per_iter"] != b["bytes_per_iter"]):
            results[name] = dict(status="changed or unknown workload")
            continue
        old, new = a["stats"], b["stats"]
        ratio = new["median_ns_per_iter"] / old["median_ns_per_iter"]
        extra = new["allocs_per_iter"] > old["allocs_per_iter"]
        results[name] = dict(status="measured", ratio=ratio, extra_allocations=extra,
                             base_ns=old["median_ns_per_iter"], candidate_ns=new["median_ns_per_iter"])
    return results


def investigate(row):
    return row["status"] == "measured" and (row["ratio"] > 1.05 or row["extra_allocations"])


def summarize(first, repeat):
    for name, row in first.items():
        if row["status"] != "measured":
            print(name, row["status"])
            continue
        label = ""
        if investigate(row):
            other = repeat[name]
            if (min(row["ratio"], other["ratio"]) > 1.10
                    or (row["extra_allocations"] and other["extra_allocations"])):
                label = "::warning::Investigate "
            else:
                label = "Rechecked "
        runs = [row] + ([repeat[name]] if repeat else [])
        print(label + name, " / ".join(
            f"{r['base_ns']:.2f} -> {r['candidate_ns']:.2f} ns ({r['ratio']:.3f}x)"
            + (" more allocations" if r["extra_allocations"] else "") for r in runs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?", default="HEAD")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--bench", action="store_true", help="Run all native benchmarks")
    modes.add_argument("--smoke", action="store_true", help="Run short native benchmarks")
    args = parser.parse_args()
    if args.bench or args.smoke:
        flags = ["--samples", "8", "--warmup-ms", "30", "--min-ms", "60"] if args.smoke else []
        for paths in batches(ROOT):
            subprocess.run(["blood", "--frozen", "bench", *flags, *paths], cwd=ROOT, check=True)
        return
    with report(ROOT / ".benchmarks" / "comparison.json") as data:
        rev = revision(args.base)
        print(f"Comparing {rev[:12]} with the working tree on one thread", flush=True)
        data.update(revision=rev, head=revision("HEAD"), **environment(),
                    dirty=bool(run(ROOT, "git", "status", "--porcelain")))
        with snapshot(rev) as root:
            run(root, "blood", "pkg", "fetch")
            data["base"] = measure(root)
            data["working_tree"] = measure(ROOT)
            data["results"] = first = compare(data["base"], data["working_tree"])
            repeat = {}
            if any(investigate(row) for row in first.values()):
                print("Repeating in reverse order for >5% slowdowns or extra allocations", flush=True)
                candidate, base = measure(ROOT), measure(root)
                repeat = compare(base, candidate)
                if {k: v["status"] for k, v in repeat.items()} != {k: v["status"] for k, v in first.items()}:
                    raise ValueError("Native workloads changed between runs")
                data["repeat"] = dict(base=base, working_tree=candidate, results=repeat)
            summarize(first, repeat)
            if any(row["status"] == "missing" for row in first.values()):
                raise ValueError("Missing native benchmark(s)")


if __name__ == "__main__":
    main()
