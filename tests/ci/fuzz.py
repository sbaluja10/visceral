"""Run one hosted shard of the VM fuzz selection, with isolated Blood stores."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

CASES = 1000
WORKERS = 3
BLOOD = ["blood", "--frozen", "--json"]
SKIP = ["--skip-tag", "verification", "--skip-tag", "assurance"]

# Approximate millions of VM steps per 30 candidates at 86926ee6.
# Scheduling hints only. Blood 0.0.28 lists paths but leaves seed metadata
# blank, so even names outside tests/fuzz must go through --fuzz.
COST = {
    "cork": 58, "pfa": 46, "invocation": 42, "compatibility": 41,
    "adobe_cid": 30, "artifact_clip": 28, "page_text": 23, "type1_program": 22,
    "cff": 22, "differences": 22, "dingbat": 22, "picture": 22, "tex_face": 22,
    "type3_marked": 22, "document_order": 22, "macroman": 21, "font_names": 21,
    "extgstate": 21, "standard_type1": 18, "ts1": 16, "tagged_page_text": 15,
    "reader": 10, "page_fonts": 8,
}


def partition(choices, count):
    costs = {}
    for item in choices:
        name = item["name"]
        if not name or name in costs:
            raise ValueError(f"Ambiguous test name: {name!r}")
        path = item["path"]
        key = Path(path).stem.removesuffix("_tests")
        costs[name] = COST.get(key, 4) if path.startswith("tests/fuzz/") else 0
    parts = [[] for _ in range(count)]
    totals = [0] * count
    for name in sorted(costs, key=lambda key: (-costs[key], key)):
        if costs[name]:
            index = min(range(count), key=totals.__getitem__)
        else:
            index = min(range(count), key=lambda i: len(parts[i]))
        parts[index].append(name)
        totals[index] += costs[name]
    if not all(parts):
        raise ValueError("Too few tests to populate all workers")
    return parts


def validate(result, names, cases):
    choices = result["choices"]
    seen = [item["name"] for item in choices]
    for item in result["exclusions"]:
        if item["why"] != "not a seeded test":
            raise ValueError(f"Unexpected exclusion: {item}")
        seen.append(item["name"])
    if (not result["ok"] or result["refused"] or result["omitted"] or not choices
            or result["executed"] != len(choices) or result["passed"] != len(choices)
            or sorted(seen) != sorted(names)):
        raise ValueError("Incomplete VM fuzz selection")
    for item in choices:
        obs = item["observation"]
        if obs["engine"] != "vm" or obs["stop"] != "Complete" or obs["ran"] != cases:
            raise ValueError(f"Incomplete VM fuzz run: {item['name']}")


def run(names):
    start = time.monotonic()
    # The default project store serializes concurrent blood test commands.
    with TemporaryDirectory() as store:
        command = [*BLOOD, "--db", store, "test", "--engine", "vm", "--fuzz", str(CASES),
                   *SKIP, "--exact", *(arg for name in names for arg in ("-k", name))]
        process = subprocess.run(command, stdout=subprocess.PIPE, text=True)
    try:
        process.check_returncode()
        result = json.loads(process.stdout)
        validate(result, names, CASES)
    except Exception:
        print(process.stdout, file=sys.stderr)
        raise
    choices = result["choices"]
    lines = [f"{len(choices)} targets × {CASES} cases in {time.monotonic() - start:.1f}s"]
    lines.extend(f"{item['name']} {item['observation']['steps']} VM steps" for item in choices)
    return "\n".join(lines)


def main(shard, total):
    if not 1 <= shard <= total:
        raise ValueError("Invalid fuzz shard")
    listing = json.loads(subprocess.check_output([*BLOOD, "test", "--list", *SKIP]))
    if (not listing["ok"] or listing["refused"] or listing["omitted"] or listing["skipped"]
            or listing["listed"] != len(listing["choices"])):
        raise ValueError("Incomplete Blood test inventory")
    parts = partition(listing["choices"], total * WORKERS)
    with ThreadPoolExecutor(WORKERS) as pool:
        workers = [pool.submit(run, names) for names in parts[shard - 1::total]]
        for worker in as_completed(workers):
            print(worker.result(), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
