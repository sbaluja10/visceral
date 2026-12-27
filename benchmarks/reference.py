"""Measure the independent Python baseline on in-memory PDF bytes."""

from io import BytesIO
from statistics import median
from timeit import repeat

from tests.differential.reference import CASES, PDFS, instructions, page_bytes


def benchmark(label, parse, payload, expected):
    if parse(payload) != expected:
        raise ValueError(f"Reference output changed for {label}")
    samples = repeat(lambda: parse(payload), number=100, repeat=7)
    seconds = median(samples) / 100
    print(f"pypdf  {label:22s}  {seconds * 1e6:9.2f} us/input  {len(payload) / seconds / 1e6:7.2f} MB/s")


def complete(data):
    return instructions(page_bytes(BytesIO(data)))


if __name__ == "__main__":
    hello = next(case for case in CASES if case["id"] == "hello")
    benchmark("decoded stream", instructions, hello["stream"].encode("latin-1"), hello["expect"])
    for name in hello["pdfs"]:
        benchmark(name, complete, (PDFS / name).read_bytes(), hello["expect"])
