"""Check every three-action table over two binary facts. Python 3.8+ and Node."""
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys

# A single stdin script can also supply verify and CORE_SOURCE in advance.
if "verify" not in globals():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from verify import verify
if "CORE_SOURCE" not in globals():
    CORE_SOURCE = (Path(__file__).resolve().parents[1] / "core.mjs").read_text("utf-8")

MENUS = [list(m) for n in (1, 2, 3) for m in combinations("ABC", n)]
FACTS = ("00", "01", "10", "11")
WEIGHTS = ((1, 1), (1, 3), (3, 1))


def experiment(tables):
    inputs = []
    for table in tables:
        rows = [dict(id=bits, handoff="choose", facts=dict(x=bits[0], y=bits[1]), allow=menu)
                for bits, menu in zip(FACTS, table)]
        for x, y in WEIGHTS:
            inputs.append(dict(costs=dict(x=x, y=y), cases=rows))

    # Pass one JSON string to Node so the module parser need not parse thousands
    # of object literals. Keep the Python inputs for independent verification.
    payload = json.dumps(inputs, separators=(",", ":"))
    script = CORE_SOURCE + "\nfor (const data of JSON.parse(" + json.dumps(payload) + ")) {\n" \
        "  console.log(JSON.stringify(compile(data)));\n}\n"
    run = subprocess.run(["node", "--input-type=module", "-"], input=script,
                         stdout=subprocess.PIPE, encoding="utf-8", check=True)
    lines = run.stdout.splitlines()
    if len(lines) != len(inputs):
        raise ValueError(f"Expected {len(inputs)} plans, received {len(lines)}")

    cheaper = zero = both = 0
    for data, line in zip(inputs, lines):
        plan = json.loads(line)
        verify(data, plan)
        fixed = plan["fixed"]
        cheaper += plan["adaptive"]["cost"] < fixed["cost"]
        zero += fixed["cost"] == 0
        both += len(fixed["fields"]) == 2
    return dict(tables=len(inputs) // len(WEIGHTS), weight_pairs=len(WEIGHTS),
                verified=len(inputs), no_fields=zero, both_fields=both,
                adaptive_cheaper_than_fixed=cheaper)


if __name__ == "__main__":
    print(json.dumps(experiment(product(MENUS, repeat=len(FACTS)))))
