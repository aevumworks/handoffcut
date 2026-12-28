"""Review a lost create response against an independently observed object roster.

This is evidence, not authorization to retry, cancel, or reuse remote work.
"""
import hashlib
import json
from collections import Counter
from poll_deadline_receipt import bounded, read

FIELDS = ("input_file_id", "endpoint", "completion_window")


def assess(contract, observation):
    if (not isinstance(contract, dict) or set(contract) != {"operation_id", *FIELDS}
            or not all(isinstance(v, str) and v for v in contract.values())):
        raise ValueError("invalid create intent")
    if (not isinstance(observation, dict)
            or set(observation) != {"operation_id", "listing_complete", "objects"}
            or observation["operation_id"] != contract["operation_id"]
            or type(observation["listing_complete"]) is not bool
            or not isinstance(observation["objects"], list)
            or len(observation["objects"]) > 10000):
        raise ValueError("invalid listing")
    matches, conflicts, ids = [], [], []
    for row in observation["objects"]:
        if (not isinstance(row, dict) or set(row) != {"id", "operation_id", *FIELDS}
                or not isinstance(row["id"], str) or not row["id"]
                or any(not isinstance(row[k], str) or not row[k] for k in FIELDS)
                or (row["operation_id"] is not None and
                    (not isinstance(row["operation_id"], str) or not row["operation_id"]))):
            raise ValueError("invalid object evidence")
        ids.append(row["id"])
        if row["operation_id"] == contract["operation_id"]:
            (matches if all(row[k] == contract[k] for k in FIELDS) else conflicts).append(row["id"])
    repeated = sorted(k for k, count in Counter(ids).items() if count > 1)
    if conflicts:
        verdict = "conflicting_intent"
    elif len(set(matches)) > 1:
        verdict = "multiple_observed"
    elif repeated or not observation["listing_complete"]:
        verdict = "listing_unverified"
    elif matches:
        verdict = "one_observed"
    else:
        verdict = "none_observed"
    return {"verdict": verdict, "matching_ids": sorted(set(matches)),
            "conflicting_ids": sorted(set(conflicts)), "repeated_ids": repeated,
            "listing_complete": observation["listing_complete"],
            "retry_authorized": False, "reuse_authorized": False}


def review(contract_raw, observation_raw, pin):
    if hashlib.sha256(contract_raw).hexdigest() != pin:
        raise ValueError("approved create intent pin mismatch")
    return assess(bounded(contract_raw), bounded(observation_raw))


def main():
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path)
    p.add_argument("observation", type=Path)
    p.add_argument("--require-contract-sha256", required=True)
    a = p.parse_args()
    try:
        result = review(read(a.contract), read(a.observation), a.require_contract_sha256)
    except (OSError, ValueError, TypeError, RecursionError):
        p.exit(2, "Invalid or unpinned creation evidence.\n")
    print(json.dumps(result, sort_keys=True))
    # Even one observed candidate is not an automatic reuse authorization.
    return 0 if result["verdict"] == "one_observed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
