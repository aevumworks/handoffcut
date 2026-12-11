"""Independent plan verifier for trusted case files. Python 3.10+, standard library."""
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import sys


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def verify(data, plan):
    """Check the cost certificate and all tree branches without calling JS."""
    rows, costs = data["cases"], data["costs"]
    dataset = {r["id"]: r for r in rows}
    ids = tuple(dataset)
    ensure(len(rows) == len(ids) and rows, "case IDs")
    ensure(plan["format"] == "handoffcut/1", "unknown format")

    def partition(group, fields):
        parts = {}
        for i in group:
            row = dataset[i]
            signature = (row["handoff"], *(row["facts"][k] for k in fields))
            parts.setdefault(signature, []).append(i)
        return {key: tuple(value) for key, value in parts.items()}

    def allowed(group):
        return set.intersection(*(set(dataset[i]["allow"]) for i in group))

    def witness(group):
        ensure(group and not allowed(group), "witness has a common action")
        ensure(len(partition(group, ())) == 1, "different handoffs")
        ensure(all(allowed(rest) for rest in combinations(group, len(group)-1)), "redundant witness")
        return {k for k in costs if len(partition(group, [k])) > 1}

    base = partition(ids, ())
    conflicts = sum(not allowed(g) for g in base.values())
    ceiling = 0
    for g in base.values():
        counts = {}
        for i in g:
            for action in dataset[i]["allow"]:
                counts[action] = counts.get(action, 0) + 1
        ceiling += max(counts.values())
    expected = dict(total=len(rows), groups=len(base), conflicts=conflicts, bestCorrect=ceiling)
    ensure(all(plan["base"][k] == v for k, v in expected.items()), "incorrect baseline")
    if conflicts:
        witness(plan["base"]["witness"])
    else:
        ensure(plan["base"]["witness"] is None, "unexpected conflict")

    if "impossible" in plan:
        ensure(not witness(plan["impossible"]), "full record distinguishes this witness")
        ensure("adaptive" not in plan and "fixed" not in plan, "inconsistent plan")
        return

    fixed = plan["fixed"]
    fields = fixed["fields"]
    ensure(sum(costs[k] for k in fields) == fixed["cost"], "fixed cost")
    ensure(all(allowed(g) for g in partition(ids, fields).values()), "fixed policy fails")
    obligations = [witness(w) for w in fixed["witnesses"]]
    # Every cheaper subset must miss at least one necessary separation.
    for n in range(len(costs)+1):
        for subset in combinations(costs, n):
            if sum(costs[k] for k in subset) < fixed["cost"]:
                ensure(any(o.isdisjoint(subset) for o in obligations), "incomplete lower bound")

    @lru_cache(maxsize=None)
    def feasible(group, budget):
        if allowed(group):
            return True
        for k, cost in costs.items():
            if cost > budget:
                continue
            parts = partition(group, (k,))
            if len(parts) > 1 and all(feasible(g, budget-cost) for g in parts.values()):
                return True
        return False

    def check_tree(group, node):
        if "branches" not in node:
            choices = node["allow"]
            ensure(node["cost"] == 0 and isinstance(choices, list) and choices
                   and len(set(choices)) == len(choices) and set(choices) == allowed(group),
                   "invalid leaf")
            return 0
        field = node["field"]
        parts = {sig[1]: g for sig, g in partition(group, (field,)).items()}
        branches = {b["value"]: b["node"] for b in node["branches"]}
        ensure(len(branches) == len(node["branches"]) and parts.keys() == branches.keys()
               and len(parts) > 1, "branch coverage")
        cost = costs[field] + max(check_tree(g, branches[v]) for v, g in parts.items())
        ensure(cost == node["cost"], "tree cost")
        ensure(not feasible(group, cost-1), "cheaper question tree exists")
        return cost

    roots = plan["adaptive"]["roots"]
    trees = {(r["handoff"],): r["node"] for r in roots}
    ensure(len(trees) == len(roots) and trees.keys() == base.keys(), "root coverage")
    highest = max(check_tree(g, trees[k]) for k, g in base.items())
    ensure(highest == plan["adaptive"]["cost"], "wrong worst case")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python verify.py CASES.json PLAN.json")
    verify(*(json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in sys.argv[1:]))
    print("Verified against the supplied cases.")
