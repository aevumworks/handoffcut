"""Review explicit ordered upload-part intent against admitted transport observations."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from poll_deadline_receipt import bounded, read

MAX_PARTS = 10000
MAX_PART = 64 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def ident(value):
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_.-]{1,128}", value) is not None


def uint(value, limit=MAX_FILE):
    return type(value) is int and 0 <= value <= limit


def shape(value, keys):
    return isinstance(value, dict) and set(value) == set(keys.split())


def review(contract_raw, observed_raw, pin):
    if not digest(pin) or sha(contract_raw) != pin:
        raise ValueError("approved part plan pin mismatch")
    c, o = bounded(contract_raw), bounded(observed_raw)
    if (not shape(c, "source_size part_size parts") or not uint(c["source_size"])
            or not uint(c["part_size"], MAX_PART) or not c["part_size"]
            or not isinstance(c["parts"], list) or len(c["parts"]) > MAX_PARTS):
        raise ValueError("invalid approved part plan")
    remaining = c["source_size"]
    for row in c["parts"]:
        if (not shape(row, "bytes sha256") or not uint(row["bytes"], MAX_PART)
                or not row["bytes"] or row["bytes"] != min(c["part_size"], remaining)
                or not digest(row["sha256"])):
            raise ValueError("invalid approved part roster")
        remaining -= row["bytes"]
    if remaining:
        raise ValueError("incomplete approved part roster")
    if (not shape(o, "trace_complete upload_id create_bytes parts complete")
            or type(o["trace_complete"]) is not bool or not ident(o["upload_id"])
            or not uint(o["create_bytes"]) or not isinstance(o["parts"], list)
            or len(o["parts"]) > MAX_PARTS):
        raise ValueError("invalid transport observation")
    complete = o["complete"]
    if (not shape(complete, "upload_id part_ids") or not ident(complete["upload_id"])
            or not isinstance(complete["part_ids"], list) or len(complete["part_ids"]) > MAX_PARTS
            or any(not ident(v) for v in complete["part_ids"])):
        raise ValueError("invalid completion observation")
    issues = set()
    seen = {}
    for row in o["parts"]:
        if (not shape(row, "id upload_id bytes sha256") or not ident(row["id"])
                or not ident(row["upload_id"]) or not uint(row["bytes"], MAX_PART)
                or not digest(row["sha256"])):
            raise ValueError("invalid observed part")
        if row["id"] in seen:
            issues.add("duplicate_observed_part_id")
        seen[row["id"]] = {"bytes": row["bytes"], "sha256": row["sha256"]}
        if row["upload_id"] != o["upload_id"]:
            issues.add("wrong_part_upload_id")
    ids = complete["part_ids"]
    if not o["trace_complete"]:
        issues.add("capture_incomplete")
    if o["create_bytes"] != c["source_size"]:
        issues.add("declared_size_changed")
    if complete["upload_id"] != o["upload_id"]:
        issues.add("wrong_completion_upload_id")
    if len(set(ids)) != len(ids):
        issues.add("duplicate_completion_id")
    if set(ids) != set(seen):
        issues.add("completion_roster_changed")
    selected = [seen.get(i) for i in ids]
    if selected != c["parts"]:
        issues.add("ordered_part_content_changed")
    return {"matched": not issues, "contract_sha256": pin,
            "part_count": len(o["parts"]), "completion_count": len(ids),
            "observed_bytes": sum(row["bytes"] for row in o["parts"]),
            "violations": sorted(issues),
            "scope": "admitted request and response IDs, not remote storage or request authorization"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path); p.add_argument("observed", type=Path)
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args()
    try:
        result = review(read(a.contract), read(a.observed), a.require_contract_sha256)
    except (ValueError, TypeError, OSError, RecursionError):
        p.exit(2, "upload part-plan evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
