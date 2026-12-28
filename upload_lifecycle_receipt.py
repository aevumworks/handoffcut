"""Review a controlled upload-helper lifecycle trace against a pinned case roster.

This is a local transport observation, not proof of remote rollback.
"""
import argparse
import json
from pathlib import Path

def review(report, contract):
    if not isinstance(contract, dict) or not contract or len(contract) > 128:
        raise ValueError("invalid case roster")
    if not isinstance(report, dict) or not isinstance(report.get("results"), list) or len(report["results"]) > 128:
        raise ValueError("invalid report")
    rows = {}
    for row in report["results"]:
        if not isinstance(row, dict) or not isinstance(row.get("mode"), str) or not row["mode"] or row["mode"] in rows:
            raise ValueError("invalid or duplicate observation")
        rows[row["mode"]] = row
    failures = []
    for name, expected in contract.items():
        if not isinstance(name, str) or not name or not isinstance(expected, dict):
            raise ValueError("invalid case")
        outcome = expected.get("outcome")
        c = expected.get("initial_concurrency")
        n = expected.get("planned")
        if outcome not in ("success","failure","cancel") or type(c) is not int or type(n) is not int or not 1 <= c <= n <= 4096:
            raise ValueError("invalid case policy")
        if name not in rows:
            failures.append({"mode": name, "reason": "missing"})
            continue
        row = rows[name]
        checks = dict(outcome=outcome, initial_concurrency=c, planned=n,
                      admitted=n if outcome == "success" else c,
                      post_return_admission=False, all_admitted_settled_before_return=True,
                      batch_count=1 if outcome == "success" else 0,
                      batch_exact_ids=outcome == "success")
        for key, value in checks.items():
            if type(row.get(key)) is not type(value) or row[key] != value:
                failures.append({"mode": name, "reason": key})
    return {"matched": not failures, "checked": len(contract), "failures": failures}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("contract", type=Path)
    args = parser.parse_args()
    try:
        def load(path):
            if path.stat().st_size > 1 << 20:
                raise ValueError("budget")
            def unique(pairs):
                obj = {}
                for k,v in pairs:
                    if k in obj: raise ValueError("duplicate key")
                    obj[k] = v
                return obj
            return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        result = review(load(args.report), load(args.contract))
    except (OSError, ValueError, TypeError, RecursionError):
        parser.exit(2, "Invalid report or contract.\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["matched"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
