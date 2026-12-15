"""Deterministic development examples. Run: python3 demo.py NEW_DIRECTORY"""
import argparse
import json
from pathlib import Path

from oracle import census
from receiver import STATIONS, commit, create, export, seal

# Inputs only: no expected cardinalities or outcomes.
WORLDS = {
    "a": [("iris", "comet", 17)],
    "b": [("iris", "fern", 8), ("iris", "comet", 17), ("iris", "lark", 19)],
    "c": [("iris", "comet", 17), ("ochre", "comet", 18)],
    "d": [("ochre", "jade", 17), ("ochre", "dawn", 17), ("iris", "jade", 17)],
}
VIEWS = [
    ("a", 16, {}), ("a", 17, {}), ("a", 17, {"replay": True}),
    ("a", 17, {"history": "latest-only"}), ("b", 17, {"history": "latest-only"}),
    ("b", 17, {}), ("b", 19, {}), ("a", 18, {"scope": ["iris"]}),
    ("c", 18, {"scope": ["iris"]}), ("c", 18, {}),
    ("c", 17, {"scope": ["ochre"]}), ("d", 17, {}),
    ("d", 17, {"history": "latest-only", "replay": True, "scope": ["ochre"]}),
]


def run(directory):
    directory = Path(directory)
    directory.mkdir(parents=True)
    for sub in ("exports", "oracle"):
        (directory / sub).mkdir()
    for tag, actions in WORLDS.items():
        root = directory / "physical" / tag
        create(root)
        for args in actions:
            commit(root, *args)
        seal(root, 20)
    report = []
    for i, (tag, cutoff, options) in enumerate(VIEWS, 1):
        key = f"q{i:02}"
        path = directory / "exports" / f"{key}.jsonl"
        root = directory / "physical" / tag
        truth = census(root, cutoff)
        (directory / "oracle" / f"{key}.json").write_text(json.dumps(truth) + "\n")
        export(root, path, cutoff, **options)
        view = json.loads(path.read_text())
        seen = {tuple(r["effect_id"]) for r in view["records"]}
        complete = view["scope"] == list(STATIONS) and view["history"] == "full"
        actual = {tuple(e) for e in truth["effect_ids"]}
        if not seen <= actual or (complete and seen != actual):
            raise RuntimeError(f"inconsistent view: {key}")
        report.append({"view": key, "world": tag, "through": cutoff,
                       "scope": view["scope"], "history": view["history"],
                       "rows": len(view["records"]), "observed_unique": len(seen),
                       "complete_by_contract": complete, "physical_count": truth["physical_count"]})
    data = {"purpose": "synthetic development only; not held out", "views": report}
    (directory / "report.json").write_text(json.dumps(data, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory")
    rows = run(parser.parse_args().new_directory)
    print("View  world  cut   rows   unique   physical   scope/history")
    for r in rows:
        print(f"{r['view']}     {r['world']}    {r['through']:>2}    {r['rows']:>2}      "
              f"{r['observed_unique']:>2}        {r['physical_count']:>2}      "
              f"{'+'.join(r['scope'])}/{r['history']}")
