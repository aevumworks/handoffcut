"""Derive a small, anonymized-by-hash example. Source and attribution in NOTICE.md."""
from hashlib import sha256
from pathlib import Path
import json
import sys

root = Path(sys.argv[1])
selected = ("N5a89faf5", "N76cf1eb1")
examples = {"costs": {"lag1": 1, "lag6": 1, "lag7": 1}, "cases": []}
prefixes = {}


def tag(text):
    token = sha256(text.encode()).hexdigest()[:12]
    if prefixes.setdefault(token, text) != text:
        raise ValueError("Hash prefix collision")
    return token


def read(suffix):
    with (root / f"pocketflow_release_{suffix}.jsonl").open(encoding="utf8") as file:
        for line in file:
            r = json.loads(line)
            if r["pair_id"] in selected:
                yield r


mem = {r["pair_id"]: r for r in read("mem")}
for r in sorted(read("history_budget_2k_arms"), key=lambda a: a["arm_id"]):
    history = mem[r["pair_id"]]["arms"][r["arm"]]
    facts = {}
    for lag in [1, 6, 7]:
        s = history[-lag]
        facts[f"lag{lag}"] = tag(json.dumps([s["action"], s["text"]], ensure_ascii=False, separators=(",", ":")))
    examples["cases"].append(dict(id=r["arm_id"], trial=r["pair_id"],
                                  handoff=tag(r["prompt"]), facts=facts, allow=r["correct"]))
print(json.dumps(examples, indent=2))
