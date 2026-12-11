"""Certify paired L2 optima on the pinned DC-Bench files. Python 3.10+.

Usage: python study/ceiling.py CACHE
The witness is an in-sample lookup table, with no access to IDs at prediction.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


REVISION = "52512929c51b722a80d0b452dd6af67c07d3f8c7"
MANIFEST = "64ecc618ff8643adc7675b5a522560a782e005f4c3840e5022b6cce7f06af25d"
DOMAINS = "carousel deskflow gatefold northwind pocketflow railplan retaildesk tabletop".split()
SHORT = "history_budget_2k_arms"
VIEWS = ("step_arms", SHORT, "ledger_events_arms", "arms")


def check(condition, description):
    if not condition:
        raise ValueError(description)


def read(cache, domain, part, hashes):
    path = cache / f"{domain}_release_{part}.jsonl"
    data = path.read_bytes()
    hashes[path.name] = sha256(data).hexdigest()
    return map(json.loads, data.splitlines())


def menu(row):
    return tuple(row["action_set"]), tuple(row.get("answer_map", {}).items())


def read_metadata(cache, hashes):
    metadata = {}
    for domain in DOMAINS:
        items = {}
        for row in read(cache, domain, "mem", hashes):
            pid = row["pair_id"]
            check(pid not in items, domain + "/" + pid)
            labels = (set(row["answers_a"]), set(row["answers_b"]))
            check(labels[0].isdisjoint(labels[1]), pid + " shared action")
            items[pid] = row["type"], menu(row), labels
        check(len(items) == 100, domain)
        metadata[domain] = items
    return metadata


def load_pairs(cache, view, hashes, metadata):
    pairs = {}
    for domain, items in metadata.items():
        records = {}
        for r in read(cache, domain, view, hashes):
            key = r["pair_id"], r["arm"]
            check(key not in records and r["arm_id"] == "".join(key), key)
            records[key] = r
        check(len(records) == 200, domain)
        for pid, (kind, request_menu, answers) in items.items():
            name = domain + "/" + pid
            actions, mapping = request_menu
            # Native surfaces may have several valid encodings of one action.
            options = mapping or [(a, a) for a in actions]
            arms = []
            for side, labels in zip("AB", answers):
                row = records.pop((pid, side))
                prompt = row["prompt"]
                if "prompt_sha256" in row:
                    check(sha256(prompt.encode()).hexdigest() == row["prompt_sha256"], name)
                check(menu(row) == request_menu, name + " menu or answer map")
                check(labels == set(row["correct"]) <= set(actions), name)
                allowed = {s for s, a in options if a in labels}
                check(allowed and {a for s, a in options if s in allowed} == labels, name)
                arms.append((prompt, allowed, sorted(labels)))
            check(not arms[0][1] & arms[1][1], name + " shared answer")
            pairs[name] = kind, request_menu, arms
        check(not records, domain + " unpaired rows")
    check(len(pairs) == 800, view)
    return pairs


def mask_numbers(prompt):
    prompt = re.sub(r"^step \d+$", "step", prompt, flags=re.M)
    return re.sub(r"^\(\d+ steps taken;", "(steps taken;", prompt, flags=re.M)


def certify(pairs, *, mask=False):
    # Each same-prompt pair must lose. For the remaining pairs, each prompt
    # must admit a single native reply shared by all arms using that prompt.
    totals = Counter()
    losses = Counter()
    groups = defaultdict(list)
    policy = {}
    menus = {}
    trials = []
    for name, (kind, request_menu, arms) in pairs.items():
        if mask:
            arms = [(mask_numbers(p), ok, labels) for p, ok, labels in arms]
        trials.append(arms)
        for prompt, _, _ in arms:
            check(menus.setdefault(prompt, request_menu) == request_menu,
                  name + " same prompt with a different menu or answer map")
        totals[kind] += 1
        if arms[0][0] == arms[1][0]:
            losses[kind] += 1
            policy[arms[0][0]] = min(arms[0][1])
        else:
            for side, (prompt, allowed, labels) in zip("AB", arms):
                groups[prompt].append((name, side, allowed, labels))

    # These fixtures have only disjoint binary conflicts. Refuse a stronger
    # claim if another release ever requires a general optimization solver.
    conflicts = []
    used = set()
    for prompt, rows in groups.items():
        common = set.intersection(*(r[2] for r in rows))
        if not common:
            names = {r[0] for r in rows}
            check(len(rows) == len(names) == 2 and names.isdisjoint(used),
                  "overlapping or higher-order conflict")
            used.update(names)
            conflicts.append({
                "promptSha256": sha256(prompt.encode()).hexdigest(),
                "arms": [{"id": n + side, "actions": labels, "replies": sorted(allowed)}
                         for n, side, allowed, labels in rows],
            })
            common = rows[0][2]
        policy[prompt] = min(common)

    ceiling = len(pairs) - sum(losses.values()) - len(conflicts)
    achieved = sum(all(policy[p] in allowed for p, allowed, _ in arms)
                   for arms in trials)
    check(achieved == ceiling, "lookup witness failed")
    return {
        "pairs": len(pairs), "identical": sum(losses.values()),
        "byType": {t: {"pairs": totals[t], "identical": losses[t]} for t in sorted(totals)},
        "crossPairConflicts": conflicts, "exactPairCeiling": ceiling,
        "lookupCorrectPairs": achieved, "distinctPrompts": len(policy),
    }


def main(cache):
    hashes = {}
    metadata = read_metadata(cache, hashes)
    report = {}
    for view in VIEWS:
        pairs = load_pairs(cache, view, hashes, metadata)
        report[view] = certify(pairs)
        if view == SHORT:
            report[SHORT + "_masked"] = certify(pairs, mask=True)
    manifest = "".join(f"{name} {digest}\n" for name, digest in sorted(hashes.items()))
    check(sha256(manifest.encode()).hexdigest() == MANIFEST, "unexpected DC-Bench files")
    print(json.dumps({"revision": REVISION, "views": report}, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
