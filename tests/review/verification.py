"""Check the published proof inventory without running Blood or importing its runner."""

import ast
import re
from collections import Counter


def manifest(source, name):
    values = [node.value for node in ast.parse(source).body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)]
    if len(values) != 1 or not isinstance(values[0], ast.Dict):
        raise ValueError(f"Expected one literal {name} manifest")
    entries = ast.literal_eval(values[0])
    if len(entries) != len(values[0].keys):
        raise ValueError(f"Duplicate key in {name}")
    for key, pair in entries.items():
        if not isinstance(pair, tuple) or len(pair) != 2 or not all(type(n) is int and n >= 0 for n in pair):
            raise ValueError(f"Invalid counts for {name} {key}")
    return entries


def inventory(label, actual, expected):
    found, wanted = Counter(iter(actual)), Counter(iter(expected))
    if found != wanted:
        missing = sorted((wanted - found).elements())
        extra = sorted((found - wanted).elements())
        raise ValueError(f"{label} missing {missing}, unexpected or duplicate {extra}")


def negative_control(body):
    """A separate counterexample test exercises a fault without exporting a graph."""
    witnesses = re.findall(r'^\s*witness\("([^"]+)",', body, re.M)
    caught = re.findall(r'^\s*verify\.breaks\("([^"]+)",.*\)\.assert_caught\(\)', body, re.M)
    return len(witnesses) == 1 and witnesses == caught


def proof_files(blood, kind, pattern, expected):
    files = {}
    for filename, source in blood.items():
        names = re.findall(pattern, source, re.M)
        tagged = re.findall(rf'^\s*@tag\("verification"\)\s*test "{kind} [^"]+"\s*{{(.*?)^}}',
                            source, re.M | re.S)
        # One graph or refinement per file. Page text also has standalone
        # negative controls, each with its own witness and matching assertion.
        if not names and not tagged:
            continue
        extra = [body for body in tagged if not re.search(pattern, body, re.M)]
        if len(names) != 1 or len(tagged) - len(extra) != 1:
            raise ValueError(f"{filename} must identify each tagged {kind} exactly once")
        if any(kind != "model" or not negative_control(body) for body in extra):
            raise ValueError(f"{filename} has a tagged {kind} without a matching negative control")
        files[filename] = names[0]
    inventory(f"Blood {kind}s", files.values(), expected)
    return files


# Most refinements use the model ID. Lexical has two adapters and Progress has none.
ADAPTERS = {
    "lexical": ["byte-classes", "boundary-step"],
    "operators": ["instructions"],
    "literal": ["literal-step"],
    "progress": [],
}


def matches(value, count):
    return value in (str(count), f"{count:,}")


def check_counts(path, text, counts):
    for noun, count in counts.items():
        found = re.findall(rf"\b([\d,]+)\s+{noun}\b", text)
        if not found or not all(matches(value, count) for value in found):
            raise ValueError(f"{path} expected {count:,} {noun}, found {found}")


def check_table(guide, graphs, models, refinements):
    table = re.search(r"^\|\s*Model\s*\|.*\n\|.*\n((?:\|.*\n)+)", guide, re.M)
    if not table:
        raise ValueError("Missing verification model table")
    sections = {}
    for section in guide.split("\n## ")[1:]:
        title, _, body = section.partition("\n")
        sections[title.lower().replace(" ", "-")] = body

    seen, linked = [], []
    for line in table[1].splitlines():
        cells = [cell.strip().strip("*") for cell in line.strip("|").split("|")]
        if len(cells) != 5:
            raise ValueError(f"Malformed verification row {line}")
        label, _, states, edges, adapters = cells
        if label == "Model totals":
            expected = tuple(map(sum, zip(*graphs.values())))
        else:
            link = re.fullmatch(r"\[[^]]+\]\(([^)]+)\)", label)
            if not link or link[1] not in models:
                raise ValueError(f"Unknown verification model {label}")
            name = models[link[1]]
            expected = graphs[name]
            ids = []
            for anchor in re.findall(r"\]\(#([^)]+)\)", adapters):
                paths = re.findall(r"\]\(([^)]+\.blood)\)", sections.get(anchor, ""))
                linked_ids = [refinements[p] for p in paths if p in refinements]
                if len(linked_ids) != 1:
                    raise ValueError(f"Expected one refinement source at #{anchor}")
                ids.extend(linked_ids)
            if not ids and adapters != "Pending":
                raise ValueError(f"{name} must link its refinements or say Pending")
            inventory(f"{name} refinements", ids, ADAPTERS.get(name, [name]))
            linked.extend(ids)
            label = name
        seen.append(label)
        if not matches(states, expected[0]) or not matches(edges, expected[1]):
            raise ValueError(f"{label} expected {expected}, found {states} states and {edges} transitions")
    inventory("Verification table", seen, [*graphs, "Model totals"])
    inventory("Linked refinements", linked, refinements.values())


def check_verification(summary, guide, report, crosscheck, blood):
    graphs = manifest(report, "GRAPHS")
    refinements = manifest(report, "REFINEMENTS")
    actions = manifest(crosscheck, "ACTIONS")
    inventory("crosscheck.py ACTIONS", actions, graphs)
    traversal = blood["crosscheck_tests.blood"]
    exports = re.findall(r'^\s*export_graph<[^>]+>\(\s*"([^"]+)"', traversal, re.M)
    # Progress is exported twice, once under the negative control's name.
    exports += re.findall(r'else\s*\{\s*"([^"]+)"\s*\}\s*export_graph<[^>]+>\(name,', traversal)
    inventory("Independent graph exports", exports, graphs)

    models = proof_files(blood, "model", r'^\s*verify_(?:model|releases)<[^>]+>\(\s*"([^"]+)"', graphs)
    adapters = proof_files(blood, "refinement",
                           r'^\s*std\.sys\.Stdio\.eprintln\("REFINEMENT (\S+) states=', refinements)
    for filename, name in adapters.items():
        sizes = re.findall(r"^\s*assert\s+states\s*==\s*(\d+)\s*&&\s*edges\s*==\s*(\d+)", blood[filename], re.M)
        if sizes != [tuple(map(str, refinements[name]))]:
            raise ValueError(f"{filename} expected {refinements[name]} for {name}, found {sizes}")

    check_table(guide, graphs, models, adapters)
    releases = sum(count for count, _ in actions.values())
    # Every pair of bytes is replayed from gap, word and comment states.
    scanner_replays = 3 * 256 * 256
    scanner = guide.partition("## Scanner refinement\n")[2].partition("\n## ")[0]
    states, edges = refinements["boundary-step"]
    check_counts("Scanner refinement", scanner, {
        "states": states, "transitions": edges, "inputs": scanner_replays,
    })
    check_counts("docs/getting-started.md", summary, {
        "scanner replays": scanner_replays,
        "finite models": len(graphs), "implementation refinements": len(refinements), "cleanup steps": releases,
    })
    check_counts("tests/verification/README.md", guide, {
        "finite models": len(graphs), "separate proofs": len(graphs), "releases": releases,
    })
