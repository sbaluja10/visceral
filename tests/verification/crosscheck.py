"""Check finite-source termination independently of verify's graph and liveness code."""

import os
import subprocess
from graphlib import CycleError, TopologicalSorter

# Counts of Release actions and strongly fair EOF actions respectively.
ACTIONS = {"lexical": (771, 3), "plain-tokens": (0, 5), "literal": (4500, 225), "operators": (92, 84),
           "graphics": (0, 644), "paths": (0, 882),
           "profiles": (0, 0), "dashes": (0, 0),
           "marked": (0, 9),
           "compatibility": (0, 66),
           "colour-spaces": (0, 1300),
           "content": (0, 0), "pipeline": (0, 0), "numbers": (9331, 0), "names": (14043, 0), "hex-strings": (11312, 0),
           "streams": (234, 0), "progress": (0, 0), "tj-arrays": (0, 0), "ascii85": (2425, 0),
           "object-streams": (0, 0),
           "xref-streams": (0, 0),
           "packed-lookup": (0, 0),
           "winansi": (0, 0),
           "indexed-streams": (0, 0), "page-fonts": (0, 0),
           "xobjects": (0, 0),
           "filter-chains": (0, 0),
           "png": (0, 0),
           "objects": (0, 0), "tounicode": (2679, 0), "resolver": (480, 0), "page-tree": (0, 0),
           "page-text": (0, 0),
           "invocation": (0, 0),
           "page-objects": (0, 0), "file-reader": (0, 0), "flate-lf": (0, 0),
           "text-runs": (0, 0),
           "xref": (0, 0), "document": (0, 0), "extraction": (0, 0)}


def check(path, name, expected):
    model = "progress" if name == "retry" else name
    graph = {}
    terminal = set()
    requests = {}
    retry = []
    releases = 0
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        status, *edges = line.split()
        if status not in {"terminal", "active"} or not edges:
            raise ValueError(f"{name} state {i} has invalid status or deadlocks")
        graph[i] = []
        for edge in edges:
            number, kind = edge.split(":")
            dest = int(number)
            graph[i].append(dest)
            if kind == "release":
                releases += 1
            elif kind == "end":
                if i in requests:
                    raise ValueError(f"{name} state {i} has duplicate EOF")
                requests[i] = dest
            elif kind == "skip" and dest == i:
                retry.append(i)
            elif kind not in {"step", "skip"}:
                raise ValueError(f"{name} unknown edge {edge}")
        if status == "terminal":
            terminal.add(i)
            if graph[i] != [i]:
                raise ValueError(f"{name} leaves terminal state {i}")

    sizes = len(graph), sum(map(len, graph.values()))
    if sizes != expected or (releases, len(requests)) != ACTIONS[model]:
        raise ValueError(f"{name} coverage changed. Measured {sizes}, {releases} releases, {len(requests)} EOF")
    if not terminal or any(dest not in graph for row in graph.values() for dest in row):
        raise ValueError(f"{name} missing terminal state or edge destination")
    if len(retry) != int(name == "retry"):
        raise ValueError(f"{name} unexpected set of repeating Skip actions {retry}")

    # A fair EOF must lead to termination under every subsequent choice.
    forced = terminal.copy()
    while more := {i for i, row in graph.items() if i not in forced and forced.issuperset(row)}:
        forced.update(more)
    if not forced.issuperset(requests.values()):
        raise ValueError(f"{name} can avoid termination after EOF")

    # A nonterminating fair run must eventually avoid every EOF-enabled state.
    # On a finite graph it must therefore contain a cycle in the remaining states.
    active = graph.keys() - terminal - requests.keys()
    remaining = {i: active.intersection(graph[i]) for i in active}
    try:
        TopologicalSorter(remaining).prepare()
    except CycleError as exc:
        if name != "retry" or exc.args[1] != retry * 2:
            raise ValueError(f"{name} can run forever on {exc.args[1]}") from exc
        remaining[retry[0]].remove(retry[0])
        TopologicalSorter(remaining).prepare()  # No second, unrelated cycle.
        print("retry control detected the repeating recovery step")
    else:
        if name == "retry":
            raise ValueError("missed the deliberate retry loop")
        print(f"{name} terminates. {sizes[0]} states, {sizes[1]} edges, {releases} releases")
    return releases


def crosscheck(root, graphs):
    if ACTIONS.keys() != graphs.keys():
        raise ValueError("Every model needs an independent graph check")
    folder = root / ".reports/verification/graphs"
    paths = {name: folder / f"{name}.txt" for name in [*graphs, "retry"]}
    for path in paths.values():
        path.unlink(missing_ok=True)
    subprocess.run(["blood", "--frozen", "test", "--engine", "native", "--tag", "assurance",
                    "-k", "independent graph"], check=True, cwd=root,
                   env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"})
    check(paths["retry"], "retry", graphs["progress"])
    return {name: check(paths[name], name, sizes) for name, sizes in graphs.items()}
