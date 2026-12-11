"""Rebuild exact inputs independently and verify plans. Use Python 3.10+."""
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import verify, ensure
from download import DOMAINS

cache, plans, report = map(Path, sys.argv[1:])
summary = json.loads(report.read_text("utf-8-sig"))
ranges = {"01": (0,1), "02": (1,2), "03-04": (2,4), "05-08": (4,8),
          "09-16": (8,16), "17-32": (16,32), "33-64": (32,64), "65+": (64,None)}


def read(part):
    with (cache / f"{domain}_release_{part}.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            yield json.loads(line)


def digest(text):
    return sha256(text.encode()).hexdigest()


for part in ("step_arms", "history_budget_2k_arms", "ledger_events_arms", "arms"):
    cases, equal, failed = [], 0, set()
    for domain in DOMAINS:
        mem = {m["pair_id"]: m for m in read("mem")}
        prompts = sorted(read(part), key=lambda r: r["pair_id"])
        ensure(len(prompts) == 200 and len(mem) == 100, "size")
        local = 0
        for pid, pair in groupby(prompts, key=lambda r: r["pair_id"]):
            a, b = sorted(pair, key=lambda r: r["arm"])
            ensure(a["arm"] == "A" and b["arm"] == "B", "wrong pair")
            ensure(a["action_set"] == b["action_set"], "action menu changed")
            ensure(a.get("answer_map") == b.get("answer_map"), "native answer mapping")
            ensure(set(a["correct"]).isdisjoint(b["correct"]), "shared action")
            local += a["prompt"].encode("utf8") == b["prompt"].encode("utf8")
            if a["prompt"] == b["prompt"]:
                failed.add(domain+"/"+pid)
            for row in (a, b):
                arm = row["arm"]
                ensure(set(row["correct"]) == set(mem[pid]["answers_"+arm.lower()]), "different labels")
                steps = [[s["action"], s["text"]] for s in reversed(mem[pid]["arms"][arm])]
                facts = {k: digest(json.dumps(steps[i:j], ensure_ascii=False, separators=(",",":")))
                         for k, (i,j) in ranges.items()}
                cases.append(dict(id=domain+"/"+row["arm_id"], trial=domain+"/"+pid,
                                  handoff=domain+"/"+digest(row["prompt"]),
                                  facts=facts, allow=row["correct"]))
        ensure(local == summary[part]["pairs"][domain], "domain count mismatch")
        equal += local
    plan = json.loads((plans/(part+".json")).read_text(encoding="utf8"))
    verify(dict(cases=cases, costs=dict.fromkeys(ranges, 1)), plan)
    row = summary[part]
    ensure(row["identical"] == equal == len(failed) and row["withinPairBound"] == 800-equal, "pair ceiling")
    # In these four views there is at most one further exclusion. One witness
    # proves necessity and the remaining nonempty intersections prove sufficiency.
    residual = {c["id"]: c for c in cases if c["trial"] not in failed}
    extra = row["additionalDrops"]
    ensure(len(extra) <= 1 and row["deterministicPairCeiling"] == 800-equal-len(extra), "joint ceiling")
    if extra:
        conflict = [residual[i] for i in row["crossWitness"]]
        ensure(len({c["handoff"] for c in conflict}) == 1
               and not set.intersection(*(set(c["allow"]) for c in conflict)), "joint witness")
    policy = {}
    for c in residual.values():
        if c["trial"] not in extra:
            policy.setdefault(c["handoff"], set(c["allow"])).intersection_update(c["allow"])
    ensure(all(policy.values()), "no matching lookup table")
    ensure(row["exactRowCeiling"] == plan["base"]["bestCorrect"], "row ceiling")
    ensure(row["staticBands"] == plan["fixed"]["fields"] and
           row["worstAdaptiveReads"] == plan["adaptive"]["cost"], "optimum")
    print(part, "identical pairs", equal, "fixed", plan["fixed"]["cost"], "adaptive", plan["adaptive"]["cost"])
