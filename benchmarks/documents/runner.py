"""Build and drive isolated native workers. No Python runs on the timed path."""

from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, distribution
import json
import math
import os
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import sys

from . import headers
from .workloads import STAGES

HERE = Path(__file__).resolve().parent
CC = os.environ.get("CC", "cc")
FLAGS = ["-std=c11", "-O3", "-Wall", "-Werror"]
SHARED = (["-dynamiclib", "-Wl,-undefined,dynamic_lookup"] if sys.platform == "darwin"
          else ["-shared", "-fPIC"])
PACKAGES = {"mupdf": ("PyMuPDF", "1.26.7"), "pdfium": ("pypdfium2", "5.16.1")}
UNSUPPORTED = {
    "pdfium": {"operations": "PDFium's public API omits source instructions"},
    "mupdf": {"objects": "No PDFium-style text object adapter"},
    "visceral": {"objects": "Source operations only, no Unicode text objects"},
}


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def environment():
    mac = sys.platform == "darwin"
    if mac:
        cpu = command("sysctl", "-n", "machdep.cpu.brand_string")
    else:
        cpu = next((row.split(":", 1)[1].strip() for row in Path("/proc/cpuinfo").read_text().splitlines()
                    if row.startswith("model name")), platform.machine())
    return {
        "head": command("git", "rev-parse", "HEAD"),
        "dirty": bool(command("git", "status", "--porcelain")),
        "os": platform.platform(), "cpu": cpu, "logical_cpus": os.cpu_count(),
        "ram_bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
        "load_average_at_start": os.getloadavg(), "python": platform.python_version(),
        "compiler": command(CC, "--version"), "flags": FLAGS, "adapter_flags": SHARED,
    }


def build_worker(directory):
    path = directory / "worker"
    subprocess.run([CC, *FLAGS, HERE / "worker.c", "-o", path, "-ldl"], check=True)
    return path


def build_adapter(directory, source, include):
    path = directory / f"{source.stem}.so"
    subprocess.run([CC, *FLAGS, *SHARED, "-I", include, "-I", HERE, source, "-o", path], check=True)
    return path


@dataclass(frozen=True)
class Adapter:
    name: str
    path: Path
    library: Path | None
    metadata: dict
    unsupported: dict[str, str] | None = None  # External adapters declare their own stage mask.


def visceral_adapter(directory):
    """Build the current parser with only the document benchmark ABI exposed."""
    package = directory / "visceral"
    shutil.copytree(HERE / "blood", package)
    shutil.copytree(HERE.parents[1] / "src", package / "src")
    path = package / "visceral.so"
    flags = ["--release", "--emit", "cdylib"]
    subprocess.run(["blood", "build", "visceral", *flags, "-o", path.name], cwd=package,
                   env={**os.environ, "BLOOD_THREADS": "1"}, stdout=sys.stderr, check=True)
    metadata = {"compiler": command("blood", "--version"), "flags": flags}
    return Adapter("visceral", path, None, metadata, UNSUPPORTED["visceral"])


def reference_adapter(directory, name):
    package, version = PACKAGES[name]
    try:
        dist = distribution(package)
    except PackageNotFoundError:
        raise FileNotFoundError(f"Missing {package}=={version}") from None
    if dist.version != version:
        raise ValueError(f"Expected {package}=={version}, found {dist.version}")
    mac = sys.platform == "darwin"
    if name == "mupdf":
        base = dist.locate_file("pymupdf")
        library = base / ("libmupdf.dylib" if mac else "libmupdf.so.26.12")
        include = base / "mupdf-devel/include"
        engine = "1.26.12"
        if f'#define FZ_VERSION "{engine}"' not in (include / "mupdf/fitz/version.h").read_text():
            raise ValueError("MuPDF headers and pinned engine differ")
    else:
        base = dist.locate_file("pypdfium2_raw")
        library = base / ("libpdfium.dylib" if mac else "libpdfium.so")
        include = headers.DIRECTORY
        engine = json.loads((base / "version.json").read_text())
        if engine["hash"] != "g" + headers.COMMIT:
            raise ValueError("PDFium engine and header revisions differ")
        for filename in headers.HEADERS:
            headers.check(filename, (include / filename).read_bytes())
    metadata = {"package": f"{package}=={version}", "version": engine,
                "library_sha256": sha256(library.read_bytes()).hexdigest()}
    return Adapter(name, build_adapter(directory, HERE / f"{name}.c", include), library, metadata,
                   UNSUPPORTED[name])


def metrics(samples, size):
    if not samples or min(samples) <= 0:
        raise ValueError("Need positive elapsed times")
    middle = median(samples)
    return {
        "median_ns": middle,
        "p95_ns": sorted(samples)[math.ceil(0.95 * len(samples)) - 1],
        "documents_per_second": 1e9 / middle,
        "input_bytes_per_second": size * 1e9 / middle,
    }


def execute(worker, adapter, case, stage, warmups=0, samples=0):
    expected = case.expected(stage)
    args = [worker, adapter.library or "", adapter.path, str(STAGES[stage]), str(len(case.data)),
            str(len(expected) // 4), str(warmups), str(samples)]
    result = subprocess.run(args, input=case.data + expected, capture_output=True, timeout=180)
    if result.returncode:
        raise ValueError(f"{adapter.name}/{case.name}/{stage} failed ({result.returncode}): "
                         f"{result.stderr.decode(errors='replace').strip()}")
    row = json.loads(result.stdout)
    if adapter.unsupported is not None and bool(row.get("unsupported")) != (stage in adapter.unsupported):
        raise ValueError(f"Unexpected stage availability: {adapter.name}/{stage}")
    if row.get("unsupported"):
        reason = (adapter.unsupported or {}).get(stage, "Stage omitted from adapter capability mask")
        return {"status": "unsupported", "reason": reason}
    if len(row["samples_ns"]) != samples:
        raise ValueError("Incomplete native sample series")
    if samples:
        row.update(metrics(row["samples_ns"], len(case.data)))
    return {
        **row, "status": "measured" if samples else "checked",
        "output_sha256": sha256(expected).hexdigest(), "allocations": None,
    }
