"""Compare an approved file-identity roster, planned effects and displayed preview.

Exact opaque identities only: this does not resolve filesystem aliases or
perform an edit, revert, confirmation, or other state change.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAX_BYTES = 256 * 1024
MAX_ROWS = 4096


def unique(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError("duplicate key")
        result[k] = v
    return result


def parse(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("byte budget")
    return json.loads(raw, object_pairs_hook=unique)


def identities(rows):
    if (not isinstance(rows, list) or len(rows) > MAX_ROWS or
            any(not isinstance(x, str) or not x or len(x) > 2048 or
                any(ord(c) < 32 for c in x) for x in rows)):
        raise ValueError("invalid identity roster")
    return set(rows)


def verify(raw, pin, observed):
    if not re.fullmatch(r"[0-9a-f]{64}", pin) or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("approval mismatch")
    contract = parse(raw)
    if not isinstance(contract, dict) or set(contract) != {"paths"}:
        raise ValueError("invalid contract")
    approved = identities(contract["paths"])
    if not approved or len(approved) != len(contract["paths"]):
        raise ValueError("approved paths must be distinct and nonempty")
    if (not isinstance(observed, dict) or set(observed) != {"plan_paths", "preview_paths", "preview_count"} or
            type(observed["preview_count"]) is not int or not 0 <= observed["preview_count"] <= MAX_ROWS):
        raise ValueError("invalid observation")
    plan = identities(observed["plan_paths"])
    preview = identities(observed["preview_paths"])
    reasons = []
    if approved != plan:
        reasons.append("planned_roster_mismatch")
    if plan != preview:
        reasons.append("preview_roster_mismatch")
    if len(preview) != len(observed["preview_paths"]):
        reasons.append("duplicate_preview_identity")
    if observed["preview_count"] != len(plan):
        reasons.append("preview_count_mismatch")
    return {"status": "rejected" if reasons else "identities_match", "reasons": reasons,
            "approved_count":len(approved),"planned_count":len(plan),"preview_count":observed["preview_count"],
            "effect_execution":"not_performed"}


def read(path):
    with Path(path).open("rb") as f:
        result = f.read(MAX_BYTES + 1)
    if len(result) > MAX_BYTES:
        raise ValueError("byte budget")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path)
    p.add_argument("observation", type=Path)
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args()
    try:
        result=verify(read(a.contract), a.require_contract_sha256, parse(read(a.observation)))
    except (ValueError, OSError, TypeError, RecursionError):
        result={"status":"unavailable"}
    print(json.dumps(result,sort_keys=True))
    return 0 if result["status"] == "identities_match" else 1


if __name__ == "__main__":
    sys.exit(main())
