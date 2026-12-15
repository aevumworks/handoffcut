"""Measure pilot agreement for one common property, not held-out accuracy."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from paired_score import compare
import importlib.util

entry = Path(__file__).resolve().parent / "sqlite" / "sqlite_receiver.py"
loader = importlib.util.spec_from_file_location("handoffcut_sqlite_pilot", entry)
sqlite = importlib.util.module_from_spec(loader)
loader.loader.exec_module(sqlite)


def sqlite_verdict(view):
    rows, complete = view
    if len({(authority, effect) for authority, effect, _, _ in rows}) > 1:
        return "no"
    if not complete:
        return "unknown"
    return "yes" if rows else "no"


def jsonl_verdict(view):
    ids = {tuple(row["effect_id"]) for row in view["records"]}
    if len(ids) > 1:
        return "no"
    if view["history"] != "full" or view["scope"] != ["iris", "ochre"]:
        return "unknown"
    return "yes" if ids else "no"


def evaluate():
    manifest, left, right, physical = [], [], [], []
    with TemporaryDirectory() as directory:
        root = Path(directory) / "out"
        subprocess.run([sys.executable,"-B",str(Path(__file__).resolve().parent / "jsonl" / "demo.py"),
                        str(root)], check=True, stdout=subprocess.DEVNULL)
        for case, sqlite_case, full_id, latest_id in [
            ("one","single","q02","q04"), ("two","duplicate-v2","q06","q05")
        ]:
            (sqlite_count, _), sqlite_full, sqlite_latest, _ = sqlite.fixture(*sqlite.CASES[sqlite_case])
            for view, qid, sdata in (("full", full_id, sqlite_full), ("latest", latest_id, sqlite_latest)):
                view_data = json.loads((root / "exports" / f"{qid}.jsonl").read_text())
                jsonl_count = json.loads((root / "oracle" / f"{qid}.json").read_text())["physical_count"]
                spec = dict(case=case, view=view, property="one-physical-effect")
                if sqlite_count != jsonl_count:
                    raise ValueError(("incompatible physical truth", spec, sqlite_count, jsonl_count))
                manifest.append(spec)
                left.append(dict(spec, status="ok", value=sqlite_verdict(sdata)))
                right.append(dict(spec, status="ok", value=jsonl_verdict(view_data)))
                physical.append(dict(spec, sqlite=sqlite_count, jsonl=jsonl_count))
    observed = compare(manifest, left, right)
    artificially_missing = [row for row in right if (row["case"], row["view"]) != ("one","latest")]
    damaged = compare(manifest, left, artificially_missing)
    if (observed["paired_valid"], observed["jointly_decisive"], observed["both_unknown"]) != (4, 2, 2):
        raise ValueError("unexpected full development run")
    if (damaged["scheduled"], damaged["paired_valid"], damaged["both_unknown"],
            damaged["right"].get("missing")) != (4, 3, 1, 1):
        raise ValueError("a missing observation was miscounted")
    return dict(physical=physical, normal=observed, missing_output_control=damaged)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))
